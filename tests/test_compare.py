"""Offline fixtures for the paired evaluator. Never contact a provider."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
import compare as c


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cases = c.load_cases()[:2]

    def test_approval(self):
        with patch.object(c, 'APPROVAL', self.root / 'approval.json'):
            c.template()
            with self.assertRaises(ValueError):
                c.approved()
            doc = c.read(c.APPROVAL)
            doc.update(reviewer='test-fixture', authorized_synthetic_nonconfidential=True)
            doc['cases'][0]['approved'] = True
            c.save(c.APPROVAL, doc)
            self.assertEqual(c.approved(), self.cases[:1])
            doc['cases'][0]['message'] += 'changed'
            c.save(c.APPROVAL, doc)
            with self.assertRaises(ValueError):
                c.approved()

    def test_isolation(self):
        c.prepare(self.cases,self.root)
        w = c.read(self.root / 'comparison.json')
        nodes = {n['name']:n for n in w['nodes']}
        self.assertTrue(nodes['Save to Google Sheets']['disabled'])
        self.assertIn(self.root.as_posix(), nodes['Save audit']['parameters']['fileName'])
        self.assertIn('Unapproved comparison input',nodes['Check comparison input']['parameters']['jsCode'])
        self.assertNotIn('body.arm',json.dumps(c.read(c.WORKFLOW)))

    def test_metrics_and_missing_reviews(self):
        case = self.cases[0]
        record = dict(case['expected'],source=case['source'],raw_message=case['message'],summary='Fixture. Example.')
        data = dict(experiment=c.experiment([case]), record=record,
                    audit=dict(status='accepted',baseline=record,reviewed=record,refined=False,
                               initial=dict(status='accepted',elapsedMs=300,candidate=record,
                                            generationMs=100,tokens=dict(total=25),
                                            reviewTokens=dict(total=15))))
        c.save(self.root/(case['id']+'.json'),data)
        items = c.review_items([case],self.root)
        c.report([case],self.root)
        path = self.root / 'human.json'
        self.assertEqual(c.human_metrics(items,{}),['3','pending','pending'])
        form = c.read(path)
        self.assertEqual(len(form['reviews']),1)
        form['reviewer'] = 'test-fixture'
        for r in form['reviews']:
            r.update(summary_factual=True,hallucination=False)
        c.save(path, form)
        c.report([case],self.root)
        report = (self.root / 'comparison.md').read_text(encoding='utf8')
        self.assertNotIn('| pending |', report)
        self.assertEqual(report.count('| 100.0% | 0.0% | 100 | 25 |'),1)
        self.assertEqual(report.count('| 100.0% | 0.0% | 300 | 40 |'),2)
        self.assertIn('| A → C | 1 | 200 | 200 | 200 |',report)
        self.assertEqual(c.summarize(items,{})[1],'100.0%')

    def test_fixed_and_regressed(self):
        items=[]
        for i,case in enumerate(self.cases):
            for arm in c.ARMS:
                record = dict(case['expected'])
                if (i==0 and arm=='A') or (i==1 and arm=='C'):
                    record['category']=None
                items.append((case,arm,dict(record=record,latency_ms=20,
                              audit=dict(status='accepted',generationRetries=0))))
        self.assertIn('| A → C | category | 1 | 1 | +0 | +0.00 |',c.paired(items))

    def test_partial_run_refused(self):
        with self.assertRaises(FileNotFoundError):
            c.report(self.cases,self.root)


if __name__ == '__main__':
    unittest.main()
