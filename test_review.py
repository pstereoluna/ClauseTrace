import json
import unittest
from review import ROOT, check, review
from replay import replay


class EvidenceTests(unittest.TestCase):
    line = 'Payment due within 45 days.'
    raw = dict(topic='payment', days=45, evidence=line)

    def test_observed_hallucination(self):
        row = check(**json.loads((ROOT / 'baseline.json').read_text()))
        self.assertEqual(row['status'], 'review')
        self.assertNotIn('days', row)

    def test_wrong_day(self):
        self.assertEqual(check(self.line, dict(self.raw, days=5))['status'], 'review')

    def test_fabricated_quote(self):
        self.assertEqual(check(self.line, dict(self.raw, evidence='pay in 45 days'))['status'], 'review')

    def test_schema(self):
        for raw in [None, [], {}, dict(self.raw, days=True), dict(self.raw, topic=[])]:
            self.assertEqual(check(self.line, raw)['status'], 'review')

    def test_omission(self):
        other = dict(topic='other', days=0, evidence='')
        self.assertEqual(check(self.line, other)['status'], 'review')

    def test_business_days(self):
        self.assertEqual(replay()[-2]['unit'], 'business days')

    def test_boundary(self):
        for n, status in [(30, 'matched'), (31, 'flag')]:
            s = f'Pay within {n} days.'
            self.assertEqual(check(s, dict(self.raw, days=n, evidence=s))['status'], status)

    def test_skip_blank_lines(self):
        self.assertEqual(len(review(self.line + '\n\n', lambda rows: [self.raw])), 1)

    def test_limits(self):
        for s in ['', 'a'*1801, 'a\n'*25]:
            with self.assertRaises(ValueError):
                review(s)

    def test_replay(self):
        rows = replay()
        self.assertEqual([r.get('days') for r in rows],
                         [45, 60, None, 15, 14, None, None, None, 30, None, None, 10, None])
        self.assertEqual([r['status'] for r in rows],
                         'flag flag other matched matched review review review matched review review matched review'.split())
        for row in rows:
            if 'days' in row:
                self.assertIn(row['evidence'], row['source'])
