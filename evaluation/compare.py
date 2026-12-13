"""Paired experiment on an isolated n8n profile. No keys, provider calls or new endpoints here."""
import argparse
import hashlib
import json
import statistics
import time
from urllib.request import Request, urlopen

from evaluate import LABELS, ROOT, WORKFLOW, load_cases, scores

OUT = ROOT.parent / '.runtime' / 'comparison'
APPROVAL = OUT / 'approval.json'
ARMS = 'ABC'


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def template():
    if APPROVAL.exists():
        old = read(APPROVAL)
        require(not old.get('reviewer') and not old.get('authorized_synthetic_nonconfidential') and
                not any(row.get('approved') for row in old['cases']), 'Existing approvals preserved. Archive approval.json first.')
        require(all(set(row) == {'approved','id','source','message','split','expected'} for row in old['cases']),
                'Edited approval file preserved. Archive it first.')
    save(APPROVAL, {'reviewer': '', 'authorized_synthetic_nonconfidential': False,
                    'cases': [dict(c, approved=False) for c in load_cases()]})


def approved():
    doc = read(APPROVAL)
    bank = {c['id']: c for c in load_cases()}
    require(doc['reviewer'].strip() and doc['authorized_synthetic_nonconfidential'] is True,
            'A human must authorize this selection for use with the free Gemini API')
    cases = []
    for item in doc['cases']:
        if item.get('approved') is not True:
            continue
        case = bank[item['id']]
        require(all(item[k] == v for k,v in case.items()), 'Case or reference labels changed')
        cases.append(case)
    require(cases and len({c['id'] for c in cases}) == len(cases), 'Select unique approved cases')
    return cases


def judge_prompt():
    prompt = (ROOT / 'gemini-prompt.txt').read_text(encoding='utf8').removesuffix('\n')
    require(prompt.strip() and not prompt.startswith('='), 'Enter a fixed, nonempty Gemini instruction')
    return prompt


def experiment(cases):
    return digest([read(WORKFLOW), cases, judge_prompt()])[:16]


def prepare(cases, folder):
    # Disposable test copy only. Production never uses request-selected modes.
    w = read(WORKFLOW)
    nodes = {n['name']: n for n in w['nodes']}
    for name in ['Gemini review', 'Final Gemini review']:
        params = nodes[name]['parameters']
        lines = params['jsonBody'].splitlines()
        prompt = json.dumps(judge_prompt(), ensure_ascii=False).replace('}}', r'\u007d\u007d')
        index = next(i for i, line in enumerate(lines) if line.strip().startswith('"system_instruction":'))
        lines[index] = '  "system_instruction": ' + prompt + ','
        params['jsonBody'] = '\n'.join(lines)
    allowed = json.dumps([c['message'] for c in cases], ensure_ascii=True)
    guard = ("if (!" + allowed + ".includes($json.body.message)) "
             "throw Error('Unapproved comparison input');\nreturn [{json:{...$json, started:Date.now()}}];")
    name = 'Check comparison input'
    w['nodes'].append(dict(name=name, id='c31c92ba-e0b0-40e0-a236-ada1da45ace4',
                           type='n8n-nodes-base.code', typeVersion=2, position=[350,-150],
                           parameters=dict(jsCode=guard)))
    valid = w['connections']['Message present?']['main'][0]
    w['connections'][name] = {'main':[valid.copy()]}
    w['connections']['Message present?']['main'][0] = [dict(node=name,type='main',index=0)]
    for name in ['Validate and score evaluation', 'Validate final evaluation']:
        params = nodes[name]['parameters']
        params['jsCode'] = ("function validateAttempt(){\n" + params['jsCode'] +
                            "\n}\nconst rows=validateAttempt();\n"
                            "rows[0].json.elapsedMs=Date.now()-$('Check comparison input').first().json.started;\n"
                            "return rows;")
    nodes['Save to Google Sheets']['disabled'] = True
    # Replay the same deterministic policy on the first candidate and its first review.
    # Both counterfactuals share the actual generation and the actual first judge call.
    build = nodes['Build audit']['parameters']
    route = nodes['Route and escalate']['parameters']['jsCode']
    build['jsCode'] = """function route($json) {
""" + route + """
}
const audit = (function(){
""" + build['jsCode'] + """
})()[0].json;
const first = audit.initial;
const baseline = route({candidate:first.status==='generation_unavailable' ? null : first.candidate})[0].json;
const reviewed = route(first)[0].json;
return [{json:{...audit,baseline,reviewed}}];"""
    nodes['Return record']['parameters']['responseBody'] = (
        "={{ { record: $('Route and escalate').first().json, audit: $('Build audit').first().json, "
        "experiment: '" + experiment(cases) + "' } }}")
    output = folder / 'output'
    for queue in ['Engineering','Product','Billing','IT-Security','Human-Escalation']:
        (output / queue).mkdir(parents=True, exist_ok=True)
    for name in ['Save to queue','Save audit']:
        p = nodes[name]['parameters']
        p['fileName'] = "={{ '" + output.as_posix().replace("'", "\\'") + "/' + " + p['fileName'].split(' + ',1)[1]
    w['name'] = 'ArcVault comparison (isolated)'
    save(folder / 'comparison.json', w)
    (folder/'prompt.txt').write_text(judge_prompt(),encoding='utf8')


def collect(cases, folder):
    # No automatic POST retries. A timeout could have committed a row or used quota.
    for case in cases:
        dest = folder / (case['id']+'.json')
        if dest.exists():
            continue
        payload = {k:case[k] for k in ('source','message')}
        req = Request('http://127.0.0.1:5788/webhook/arcvault/intake',
                      json.dumps(payload).encode(), {'Content-Type':'application/json'})
        t = time.monotonic()
        with urlopen(req, timeout=1800) as response:
            data = json.load(response)
        data['webhook_ms'] = round(1000*(time.monotonic()-t))
        require(data.get('experiment') == experiment(cases) and
                data['record']['raw_message'] == case['message'] and data['record']['source']==case['source'],
                'Wrong workflow or test case')
        save(dest, data)
        print(case['id'], data['audit']['status'], flush=True)
        if data['audit']['status'].endswith('_unavailable'):
            raise RuntimeError('Stopped on unavailable provider. Inspect the saved audit before resuming.')


def review_items(cases, folder):
    items = []
    for case in cases:
        data = read(folder / (case['id']+'.json'))
        require(data['experiment']==experiment(cases), 'Mismatched observation')
        audit = data['audit']
        first = audit['initial']
        for arm, record in zip(ARMS,[audit['baseline'],audit['reviewed'],data['record']]):
            require(record['raw_message']==case['message'] and record['source']==case['source'],
                    'Unpaired observation')
            last = audit['final'] if arm=='C' and audit['refined'] else first
            record = dict(record, escalation_flag=record['routing_destination']=='Human Escalation')
            totals = [first['tokens']['total']]
            status = last['status']
            if arm=='A':
                status = 'generation_unavailable' if status=='generation_unavailable' else 'baseline'
            else:
                totals.append(first['reviewTokens']['total'])
            if last is not first:
                totals.extend([last['tokens']['total'], last['reviewTokens']['total']])
                status = audit['status']
            view = dict(status=status, totals=totals, generationRetries=int(last is not first),
                        selectedAttempt=audit.get('selectedAttempt') if arm=='C' else None,
                        elapsedMs=first['generationMs'] if arm=='A' else last['elapsedMs'])
            items.append((case,arm,dict(record=record,audit=view,latency_ms=view['elapsedMs'])))
    return items


def review_form(items, path):
    if path.exists():
        return
    # Hide arm names and judge scores. Review only published predictions.
    forms = {digest(data['record']):{'key':digest(data['record']), 'ticket':c['message'], 'record':data['record'],
              'summary_factual':None, 'hallucination':None} for c,arm,data in items
             if data['record']['summary'] is not None}
    save(path, {'reviewer':'', 'reviews':sorted(forms.values(),key=lambda f:f['key'])})


def human_metrics(group, reviews):
    published = [d for c,arm,d in group if d['record']['summary'] is not None]
    verdicts = [reviews.get(digest(d['record']),{}) for d in published]
    def rate(key):
        if not verdicts or any(type(v.get(key)) is not bool for v in verdicts):
            return 'pending' if verdicts else 'N/A'
        return f"{sum(v[key] for v in verdicts)/len(verdicts):.1%}"
    return [str(len(published)), rate('summary_factual'), rate('hallucination')]


def summarize(group, reviews):
    pairs = [(c,d['record']) for c,arm,d in group]
    values = [scores(pairs,'category',label) for label in LABELS]
    macro = [statistics.mean(v) for v in zip(*values)]
    exact = statistics.mean(c['expected']['category']==r['category'] for c,r in pairs)
    recall = scores(pairs,'escalation_flag',True)[1] if any(c['expected']['escalation_flag'] for c,r in pairs) else None
    audits = [d['audit'] for c,arm,d in group]
    totals = [total for audit in audits for total in audit['totals']]
    tokens = str(sum(totals)) if None not in totals else 'incomplete'
    failures = sum(a['status'].endswith('_unavailable') for a in audits)
    return [str(len(group)), *(f'{m:.1%}' for m in [exact,*macro[:3]]),
            'N/A' if recall is None else f'{recall:.1%}', *human_metrics(group,reviews),
            'N/A' if any(d['latency_ms'] is None for _,_,d in group) else str(round(statistics.mean(d['latency_ms'] for _,_,d in group))), tokens,
            str(sum(a['generationRetries'] for a in audits)),
            str(failures)]

def paired(items):
    lines = ['', '## What changed on the same tickets?', '',
             '| Comparison | Field | Fixed | Regressed | Net correct | Change (pp) |',
             '|---|---|---:|---:|---:|---:|']
    groups = {arm:[(c,d) for c,a,d in items if a==arm] for arm in ARMS}
    n = len(groups['A'])
    times = []
    for left,right in [('A','C'),('A','B'),('B','C')]:
        pairs = list(zip(groups[left],groups[right],strict=True))
        for key in ['category','priority','routing_destination','escalation_flag']:
            fixed = lost = 0
            for (case,a),(other,b) in pairs:
                require(case==other, 'Cases must match across arms')
                truth = case['expected'][key]
                before = a['record'][key]==truth
                after = b['record'][key]==truth
                fixed += after and not before
                lost += before and not after
            net = fixed-lost
            lines.append(f'| {left} → {right} | {key} | {fixed} | {lost} | {net:+d} | {100*net/n:+.2f} |')
        deltas = sorted(b['latency_ms']-a['latency_ms'] for (_,a),(_,b) in pairs
                        if a['latency_ms'] is not None and b['latency_ms'] is not None)
        if deltas:
            times.append(f'| {left} → {right} | {len(deltas)} | {statistics.mean(deltas):.0f} | '
                         f'{statistics.median(deltas):.0f} | {deltas[(95*len(deltas)-1)//100]} |')
    lines += ['', '| Added latency | Pairs | Mean ms | Median ms | P95 ms |','|---|---:|---:|---:|---:|',*times]
    refined = [d['audit'] for _,d in groups['C'] if d['audit']['generationRetries']]
    wins = sum(a['selectedAttempt']==2 for a in refined)
    lines += ['', f'{len(refined)}/{n} tickets triggered a second generation. The revision was selected {wins} times.',
              '', 'A uses Ollama duration. B and C measure wall time from before generation through validation, '
              'including HTTP overhead and retries. Timing excludes shared queue, Sheets and response time. '
              'Added latency excludes pairs without timing.']
    if any(d['audit']['status'].endswith('_unavailable') for _,_,d in items):
        lines += ['', '**Provider failures occurred. Do not infer model improvement from this run.**']
    return lines


def report(cases, folder):
    items = review_items(cases, folder)
    path = folder / 'human.json'
    review_form(items, path)
    form = read(path)
    reviews = {r['key']:r for r in form['reviews']} if form['reviewer'].strip() else {}
    for c,arm,data in items:
        v = reviews.get(digest(data['record']))
        if v:
            require(v['record']==data['record'] and v['ticket']==c['message'], 'Review content changed')
    lines = ['# Paired ArcVault run', '', 'Experiment '+experiment(cases), '',
             'A = Mistral alone. B = first Gemini review only. C = review plus at most one revision. '
             'All use the exact same first prediction. A → C is the main comparison.', '',
             '| Arm | N | Accuracy | Macro P | Macro R | Macro F1 | Escalation recall | Published summaries | Human factuality | Human hallucinations | Mean ms | Total tokens | Refinements | Unavailable |',
             '|---' * 14 + '|']
    for arm in ARMS:
        group = [row for row in items if row[1]==arm]
        lines.append('| '+' | '.join([arm,*summarize(group,reviews)])+' |')
    lines.extend(paired(items))
    lines += ['', 'All approved cases count. Abstentions count as wrong categories. Human rates cover only released summaries and records. '
              'Missing human labels are pending. An unavailable provider invalidates a clean model comparison. '
              'Macro metrics include all five classes, with undefined ratios counted as zero.']
    (folder/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['template','prepare','run','report'])
    action=parser.parse_args().action
    if action=='template':
        template()
        print(APPROVAL)
        return
    cases=approved()
    folder=OUT/experiment(cases)
    print(folder, flush=True)
    if action=='prepare':
        prepare(cases,folder)
    else:
        if action=='run':
            collect(cases,folder)
        report(cases,folder)


if __name__=='__main__':
    main()
