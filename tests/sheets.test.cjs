// Run with node --test tests/sheets.test.cjs. Only the trusted local export is evaluated.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const workflow = require('../workflows/arcvault-triage.json');
const root = process.env.N8N_HOME || path.join(process.env.APPDATA, 'npm/node_modules/n8n');
const {router} = require(path.join(root, 'node_modules/n8n-nodes-base/dist/nodes/Google/Sheet/v2/actions/router.js'));
const headers = fs.readFileSync(path.join(__dirname, '../docs/tickets.csv'), 'utf8').trim().split(',');
const node = name => workflow.nodes.find(n => n.name === name);
const params = name => node(name).parameters;
const sheet = node('Save to Google Sheets');
test('Documented prompts match the Ollama request', () => {
  const docs = fs.readFileSync(path.join(__dirname, '../docs/prompt-documentation.md'), 'utf8').replaceAll('\r\n','\n');
  // Match the opening fence length so JSON examples inside the system prompt stay intact.
  const prompts = [...docs.matchAll(/^(`{3,})text\n([\s\S]*?)\n\1$/gm)].map(match => match[2]);
  assert.equal(prompts.length, 2);
  const template = params('Triage with Mistral').jsonBody;
  const body = JSON.parse(template.slice(3,-2).replace('$json.body.message', '"{{ $json.body.message }}"'));
  assert.deepEqual(body.messages, [
    { role: 'system', content: prompts[0] },
    { role: 'user', content: prompts[1] },
  ]);
});
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'arcvault-'));
test.after(() => fs.rmSync(temp, {recursive:true, force:true}));
let id = 0;
const fixture = {
  category:'Bug Report', priority:'Medium', confidence:0.94, active_disruption:false,
  summary:{first:'The export fails.', second:'The customer reports E17.'},
  extracted_entities:['export','E17'], urgency_signal:'None stated',
  charged:'', expected:'', stated_difference:'',
};
const billing = {category:'Billing Issue', charged:'1200', expected:'700'};
const human = 'Human Escalation';

// Exercise n8n's installed Sheets router, upsert and serialization. Stub only OAuth HTTP.
async function save(row, rows, failure) {
  const parameters = structuredClone(sheet.parameters);
  parameters.sheetName.value = 'Tickets_Test';
  parameters.columns.value = row;
  const context = {
    getNode: () => sheet, getInputData: () => [{json:row}], continueOnFail: () => true,
    getNodeParameter(key, i, fallback, opts) {
      const value = key.replace(/\[(\w+)\]/g, '.$1').split('.').reduce((v,k)=>v?.[k], parameters);
      return opts?.extractValue ? value.value : value ?? fallback;
    },
    helpers:{async requestOAuth2(type, {method, qs, body}) {
      assert.equal(type,'googleSheetsOAuth2Api');
      if (failure && failure !== 'lost') throw {statusCode:failure, message:'private detail'};
      if (method === 'GET') return qs.fields
        ? {sheets:[{properties:{sheetId:1,title:'Tickets_Test'}}]}
        : {values:[headers,...rows]};
      assert.equal(qs.valueInputOption ?? body.valueInputOption, 'RAW');
      if (body.data) {
        for (const cell of body.data) {
          const [,col,num] = /!([A-O])(\d+)$/.exec(cell.range);
          rows[num-2][col.charCodeAt(0)-65] = cell.values[0][0];
        }
      } else {
        rows.push(...body.values);
      }
      if (failure === 'lost') throw {statusCode:503, message:'private detail'};
      return {};
    }},
  };
  const [[output]] = await router.call(context);
  return output.error;
}

async function submit(overrides={}, options={}) {
  const body = options.body ?? {source:'Email',message:'Export fails with E17'};
  const rows = options.rows ?? [];
  const before = rows.length;
  const results = {Intake:{body}};
  const $ = name => ({first:()=>({json:results[name]}),isExecuted:Object.hasOwn(results,name)});
  const execution = {id:String(++id)};
  function evaluate(expression, json, run=0) {
    return Function('$','$json','$runIndex','$execution','$now','return ('+expression.slice(3,-2)+')')(
      $,json,run,execution,{toMillis:Date.now});
  }
  const condition = name => params(name).conditions.conditions[0].leftValue;
  const code = (name,json) => Function('$','$json','$execution',params(name).jsCode)($,json,execution)[0].json;
  const response = params('Return record');
  const url = evaluate(params('Triage with Mistral').url,{body});
  if (!url) {
    assert.throws(()=>code('Route and escalate',{error:'invalid input'}),/non-empty message/);
    assert.equal(rows.length,before);
    const error = {error:'invalid input'};
    assert.match(evaluate(response.responseBody,error).error,/non-empty message/);
    return {status:evaluate(response.options.responseCode,error),rows};
  }
  assert.equal(url,'http://localhost:11434/api/chat');
  const model = options.model ?? {created_at:'2026-01-01T00:00:00.000Z',message:{content:JSON.stringify({...fixture,...overrides})}};
  results['Triage with Mistral'] = model;
  const record = results['Route and escalate'] = code('Route and escalate',model);
  const file = evaluate(params('Save JSON locally').fileName);
  const local = path.join(temp,path.basename(file));
  fs.writeFileSync(local, JSON.stringify(record),{flag:'wx'});
  results['Save JSON locally'] = {fileName:file};
  const mapRow = input => Object.fromEntries(Object.entries(sheet.parameters.columns.value)
    .map(([k,v])=>[k,evaluate(v,input)]));
  const row = mapRow(record);
  assert.deepEqual(Object.keys(row),headers);
  assert.equal(row.ticket_id,'AV-'+execution.id);
  assert.ok(Number.isFinite(Date.parse(row.created_at)));
  assert.deepEqual(mapRow({error:'retry'}),row);
  if (model.created_at) assert.equal(row.created_at,model.created_at);
  let attempts = 0;
  while (true) {
    const error = await save(row,rows,(options.failures ?? [])[attempts++]);
    if (!error) break;
    if (!evaluate(condition('Retry transient failure?'),{error},attempts-1)) {
      const failure = params('Report Sheets failure');
      assert.deepEqual(JSON.parse(fs.readFileSync(local)),record);
      assert.deepEqual(evaluate(failure.responseBody),{ticket_id:row.ticket_id,status:'sheets_write_failed',local_saved:true});
      return {status:failure.options.responseCode,attempts,rows};
    }
    assert.ok(attempts < 2);
  }
  assert.equal(rows.length,before+1);
  assert.deepEqual(rows.at(-1),Object.values(row));
  assert.deepEqual(JSON.parse(row.record_json),record);
  assert.deepEqual(JSON.parse(row.extracted_entities),record.extracted_entities);
  assert.deepEqual(JSON.parse(fs.readFileSync(local)),record);
  assert.equal(evaluate(response.options.responseCode,results['Save JSON locally']),200);
  assert.deepEqual(evaluate(response.responseBody,results['Save JSON locally']),record);
  assert.equal(record.priority,record.category ? (overrides.priority ?? fixture.priority) : null);
  assert.equal(row.priority,record.priority ?? '');
  assert.equal(row.confidence,record.confidence ?? '');
  assert.deepEqual(Object.keys(record),['source','raw_message','category','priority','confidence',
    'core_issue','extracted_entities','urgency_signal','summary','escalation_flag','routing_destination','escalation_reason']);
  assert.equal(row.core_issue,record.core_issue ?? '');
  assert.equal(row.urgency_signal,record.urgency_signal ?? '');
  assert.equal(row.escalation_flag,record.escalation_flag);
  assert.equal(row.escalation_reason,record.escalation_reason ?? '');
  assert.equal(record.core_issue,record.category ? fixture.summary.first : null);
  assert.equal(record.urgency_signal,record.category ? fixture.urgency_signal : null);
  assert.equal(row.raw_message,body.message);
  assert.equal(row.summary,record.summary ?? '');
  return {row,record,rows,attempts};
}

test('Workflow wiring and schema',()=>{
  assert.equal(headers.length,15);
  assert.deepEqual(workflow.nodes.filter(n=>n.type.endsWith('.httpRequest')).map(n=>n.name),['Triage with Mistral']);
  assert.equal(node('Triage with Mistral').onError,'continueRegularOutput');
  assert.deepEqual(sheet.parameters.columns.schema.map(s=>s.id),headers);
  assert.deepEqual(sheet.parameters.columns.matchingColumns,['ticket_id']);
  assert.equal(sheet.onError,'continueErrorOutput');
  assert.equal(sheet.parameters.sheetName.value,'Tickets');
  const links = name => workflow.connections[name].main.map(branch=>branch.map(link=>link.node));
  assert.deepEqual(links('Intake'),[['Triage with Mistral']]);
  assert.deepEqual(links('Triage with Mistral'),[['Route and escalate']]);
  assert.deepEqual(links('Route and escalate'),[['Encode record',sheet.name],['Return record']]);
  assert.deepEqual(links('Encode record'),[['Save JSON locally']]);
  assert.deepEqual(links('Save JSON locally'),[['Merge']]);
  assert.deepEqual(links(sheet.name),[['Merge'],['Retry transient failure?']]);
  assert.equal(workflow.connections['Save JSON locally'].main[0][0].index,0);
  assert.equal(workflow.connections[sheet.name].main[0][0].index,1);
  assert.equal(params('Merge').chooseBranchMode,'waitForAll');
  assert.deepEqual(links('Merge'),[['Return record']]);
  assert.deepEqual(links('Retry transient failure?'),[['Wait before retry'],['Report Sheets failure']]);
  assert.deepEqual(links('Wait before retry'),[[sheet.name]]);
});
for (const [label,fields,destination] of [
  ['Bug',{},'Engineering'],['Feature',{category:'Feature Request',priority:'Low'},'Product'],
  ['Technical',{category:'Technical Question'},'IT/Security'],
  ['Billing',{category:'Billing Issue',charged:'900'},'Billing'],
  ['Outage',{category:'Incident/Outage',priority:'High',active_disruption:true},human],
  ['Low confidence',{confidence:0.69},human],
  ['Above $500',{...billing,expected:'699.99'},human],
  ['Exactly $500',billing,'Billing'],['Exactly 0.70',{confidence:0.70},'Engineering'],
]) test(label,async()=>{
  const {row} = await submit(fields);
  assert.equal(row.routing_destination,destination);
  assert.equal(row.escalation_flag,destination===human);
  assert.equal(Boolean(row.escalation_reason),row.escalation_flag);
});
for (const body of [{},{message:42},{message:' \n '}]) test('Reject '+JSON.stringify(body),async()=>{
  assert.deepEqual(await submit({},{body}),{status:400,rows:[]});
});
for (const [label,model] of [['Offline',{error:'timeout'}],['Malformed',{message:{content:'{'}}],
  ['Unexpected fields',{message:{content:JSON.stringify({...fixture,extra:true})}}]]) {
  test(label,async()=>{
    const {row,record}=await submit({},{model});
    assert.equal(row.routing_destination,human);
    assert.equal(row.escalation_flag,true);
    assert.equal(row.escalation_reason,model.error ? 'Model inference failed' : 'Invalid model output');
    assert.equal(row.summary,'');
    assert.equal(record.summary,null);
    assert.equal(record.confidence,null);
  });
}
test('Authentication refused',async()=>{
  assert.deepEqual(await submit({},{failures:[401]}),{status:503,attempts:1,rows:[]});
});
test('Temporary error',async()=>assert.equal((await submit({},{failures:[503]})).attempts,2));
test('Retry exhausted',async()=>assert.deepEqual(await submit({},{failures:[429,503]}),{status:503,attempts:2,rows:[]}));
test('Lost acknowledgement upserts same ID',async()=>assert.equal((await submit({},{failures:['lost']})).attempts,2));
test('Multiline',async()=>assert.equal((await submit({},{body:{message:'a\nb'}})).row.raw_message,'a\nb'));
test('Multiple entities',async()=>assert.deepEqual(JSON.parse((await submit()).row.extracted_entities),fixture.extracted_entities));
test('Formula text',async()=>{
  const body={source:'+1',message:'=1+2'};
  assert.equal((await submit({},{body})).row.raw_message,body.message);
});
test('Sequential submissions',async()=>{
  const rows=[];
  for (let i=0;i<3;i++) await submit({},{rows});
  assert.equal(new Set(rows.map(r=>r[0])).size,3);
});
test('Multiple escalation triggers',async()=>{
  const {row}=await submit({...billing,charged:'1300',confidence:0,active_disruption:true});
  assert.equal(row.routing_destination,human);
  assert.equal(row.escalation_reason,'Confidence below 0.70; Active service disruption; Billing discrepancy exceeds $500');
});
