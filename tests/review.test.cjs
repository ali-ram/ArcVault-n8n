const {test} = require('node:test');
const assert = require('node:assert/strict');
const workflow = require('../workflows/arcvault-triage.json');
const params = name => workflow.nodes.find(n=>n.name===name).parameters;
const code = name => Function('$json','$',params(name).jsCode);
const ticket = 'Everyone is locked out.';
const candidate = {
  category:'Incident/Outage', priority:'High', confidence:0.99, active_disruption:true,
  extracted_entities:[], urgency_signal:'Everyone', summary:{first:ticket,second:'No more details.'},
  charged:'', expected:'', stated_difference:'',
};
const content = data => ({message:{content:JSON.stringify(data)},prompt_eval_count:3,eval_count:7});
function route(s) {
  return code('Route and escalate')(s,()=>({first:()=>({json:{body:{message:ticket}}})}))[0].json;
}
function scores() {
  const fields=['category','priority','confidence','extracted_entities','urgency_signal','summary.first',
    'summary.second','active_disruption','charged','expected','stated_difference'];
  return Object.fromEntries(fields.map(k=>[k,{score:100,issue:'ok',feedback:'',material:false,evidence:'locked out'}]));
}
function gemini(result=scores()) {
  return {statusCode:200,data:JSON.stringify({status:'completed',usage:{total_tokens:42},
    steps:[{type:'model_output',content:[{type:'text',text:JSON.stringify(result)}]} ]})};
}
function poor() {
  const fields=scores();
  Object.assign(fields['summary.second'],{score:99,issue:'other',material:true,feedback:'Remove invented cause'});
  return gemini(fields);
}

const initial = 'Validate and score evaluation';
const final = 'Validate final evaluation';
function refs(items) {
  return name => ({
    first:()=>({json:items[name]}),
    all:()=>items[name] ? [{json:items[name]}] : []
  });
}
function review(response=gemini(), reply=content(candidate), name=initial) {
  return code(name)(response,refs({Intake:{body:{message:ticket}},
    [name===initial?'Triage with Mistral':'Refine with Mistral']:reply}))[0].json;
}
function select(a,b) {
  return code('Select candidate or escalate')(b,refs({[initial]:a}))[0].json;
}
function rated(score, name=initial) {
  const grades=scores();
  for (const field of Object.values(grades)) Object.assign(field,{score,issue:'missing',feedback:'Check details'});
  return review(gemini(grades),content(candidate),name);
}
test('One webhook, unique nodes, reachable graph and valid references',()=>{
  const names=new Set(workflow.nodes.map(n=>n.name));
  assert.equal(names.size,workflow.nodes.length);
  assert.equal(workflow.nodes.filter(n=>n.type.endsWith('.webhook')).length,1);
  const seen=new Set(['Intake']);
  for(const name of seen) for(const link of workflow.connections[name]?.main.flat()??[]) seen.add(link.node);
  assert.deepEqual(seen,names);
  for(const n of workflow.nodes) {
    for(const m of JSON.stringify(n.parameters).matchAll(/\$\('([^']+)'\)/g)) assert.ok(names.has(m[1]),m[1]);
    if(n.type.endsWith('.code')) code(n.name);
  }
});
test('Both Gemini requests use the same fixed instruction, schema and credential type',()=>{
  const prompt=require('node:fs').readFileSync(require('node:path').join(__dirname,'../evaluation/gemini-prompt.txt'),'utf8').trimEnd().replaceAll('\r','');
  for(const name of ['Gemini review','Final Gemini review']){
    const node=workflow.nodes.find(n=>n.name===name), p=node.parameters;
    assert.equal(p.url,'https://generativelanguage.googleapis.com/v1beta/interactions');
    assert.equal(p.genericAuthType,'httpHeaderAuth');
    assert.equal(p.options.response.response.neverError,true);
    assert.equal(p.options.response.response.responseFormat,'text');
    assert.equal(node.maxTries,2);
    const req=Function('$','$json','return '+p.jsonBody.slice(3,-2))(refs({Intake:{body:{message:ticket}}}),
      {message:{content:{parseJson:()=>candidate}}});
    assert.equal(req.system_instruction,prompt);
    assert.deepEqual(req.response_format.schema.required,Object.keys(scores()));
    assert.deepEqual(JSON.parse(req.input),{ticket,candidate});
    assert.equal(req.store,false);
  }
});
test('Accepted review cannot suppress an outage',()=>{
  const a=review();
  assert.equal(a.status,'accepted');
  assert.equal(route(a).routing_destination,'Human Escalation');
  assert.deepEqual([a.tokens.total,a.reviewTokens.total],[10,42]);
});
test('Acceptance threshold is inclusive on both branches',()=>{
  for(const name of [initial,final]){
    assert.equal(rated(85,name).status,'accepted');
    assert.equal(rated(84,name).status,'quality_rejected');
  }
  assert.equal(params(final).jsCode,params(initial).jsCode.replace('Triage with Mistral','Refine with Mistral'));
});
test('Material error vetoes 99.9 and feedback reaches the unchanged generator',()=>{
  const a=review(poor());
  assert.equal(a.score,99.9);
  assert.equal(a.veto,true);
  const body=(name,item)=>Function('$','$json','return '+params(name).jsonBody.slice(3,-2))(refs({Intake:{body:{message:ticket}}}),item);
  const first=body('Triage with Mistral',{body:{message:ticket}}), second=body('Refine with Mistral',a);
  assert.deepEqual(first.messages[0],second.messages[0]);
  assert.deepEqual(first.format,second.format);
  const input=JSON.parse(second.messages[1].content);
  assert.deepEqual(input.prior,candidate);
  assert.deepEqual(input.corrections,['summary.second: Remove invented cause']);
  assert.equal(input.ticket,ticket);
});
test('A valid revision can win after a veto',()=>{
  const selected=select(review(poor()),rated(85,final));
  assert.equal(selected.selectedAttempt,2);
  assert.equal(selected.status,'accepted');
});
test('Two vetoes withhold analysis',()=>{
  const selected=select(review(poor()),review(poor()));
  assert.equal(selected.selectedAttempt,null);
  assert.equal(route(selected).category,null);
  assert.equal(route(selected).routing_destination,'Human Escalation');
});
test('Best safe result below threshold is for humans only, first wins ties',()=>{
  for(const [a,b,i] of [[80,79,1],[80,80,1],[70,80,2]]){
    const result=select(rated(a),rated(b,final));
    assert.equal(result.selectedAttempt,i);
    assert.equal(route(result).routing_destination,'Human Escalation');
  }
});
test('Invalid generation on either branch fails closed',()=>{
  for(const name of [initial,final]) for(const reply of [{},{message:{content:'bad'}},content({...candidate,confidence:2})]){
    const result=review(gemini(),reply,name);
    assert.equal(result.status,'generation_unavailable');
    assert.equal(route(result).category,null);
  }
});
test('Quotes may be empty but cannot be fabricated',()=>{
  const r=scores();
  r.category.evidence='';
  assert.equal(review(gemini(r)).status,'accepted');
  r.category.evidence='bogus';
  assert.equal(review(gemini(r)).status,'review_unavailable');
});
test('Missing fields, malformed reviews and incomplete output never pass',()=>{
  const r=scores(); delete r.category;
  for(const x of [gemini(r),{statusCode:200,data:'bad'},gemini({})])
    assert.equal(review(x).status,'review_unavailable');
});
test('Provider failures never trigger a correction or leak diagnostics',()=>{
  for(const statusCode of [401,403,429,503,0]){
    const result=review({statusCode,error:'secret'});
    assert.equal(result.status,'review_unavailable');
    assert.ok(!JSON.stringify(result).includes('secret'));
    assert.equal(route(result).routing_destination,'Human Escalation');
  }
});
test('Second review failure never promotes the first rejected candidate',()=>{
  const selected=select(rated(80),review({statusCode:429},content(candidate),final));
  assert.equal(selected.selectedAttempt,null);
  assert.equal(route(selected).category,null);
});
