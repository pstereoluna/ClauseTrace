import io
import json
import unittest
from pathlib import Path
from audit import bank_csv, parse, reconcile
from workbook import workbook
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent


def sample():
    return [dict(role=k, name=n, pages=[dict(page=1,method='Sample',original=t,text=t)])
            for k,n,t in json.loads((ROOT/'demo.json').read_text())]


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.docs=sample()

    def change(self,n,old,new):
        p=self.docs[n]['pages'][0]
        self.assertIn(old,p['text'])
        p['text']=p['text'].replace(old,new)

    def finding(self,title):
        return next(r for r in reconcile(self.docs)['rows'] if r['title']==title)

    def test_demo(self):
        report=reconcile(self.docs)
        self.assertEqual([r['title'] for r in report['rows'] if r['status']=='Exception'],
                         ['Contract vs billed','Service period','Settlement deadline'])
        self.assertEqual(self.finding('Settlement deadline')['detail'],'15 days late')
        self.assertEqual(self.finding('Invoice vs paid')['status'],'Match')

    def test_missing_payment(self):
        self.docs=self.docs[:2]
        self.assertEqual(self.finding('Invoice vs paid')['status'],'Review')

    def test_partial_payment(self):
        self.docs.pop()
        self.assertEqual(self.finding('Invoice vs paid')['status'],'Exception')
        self.assertEqual(self.finding('Settlement deadline')['status'],'Review')

    def test_duplicate_transfer(self):
        self.change(3,'TX-002','TX-001')
        self.assertEqual(self.finding('Payment link')['status'],'Exception')
        self.assertEqual(self.finding('Invoice vs paid')['status'],'Review')

    def test_duplicate_invoice(self):
        self.docs.append(self.docs[1])
        self.assertEqual(self.finding('Contract vs billed')['status'],'Review')

    def test_two_invoices(self):
        second=sample()[1]
        second['pages'][0]['text']=second['pages'][0]['text'].replace('INV-102','INV-103')
        self.docs.append(second)
        self.assertEqual(self.finding('Contract vs billed')['actual'],'USD 210,000.00')

    def test_unknown_reference(self):
        self.change(3,'INV-102','INV-999')
        self.assertEqual(self.finding('Payment link')['status'],'Exception')

    def test_amount_precision(self):
        self.change(2,'60,000.00','59,999.99')
        self.assertEqual(self.finding('Invoice vs paid')['actual'],'USD 104,999.99')
        self.assertIsNone(parse('amount','EUR 20.00'))
        self.assertIsNone(parse('amount','$12,34.00'))

    def test_ambiguous_fields(self):
        self.change(1,'Total:', 'Total: 19.00\nTotal:')
        self.assertEqual(self.finding('Contract vs billed')['status'],'Review')

    def test_business_days(self):
        self.change(0,'calendar days','business days')
        self.assertEqual(self.finding('Settlement deadline')['status'],'Review')

    def test_csv(self):
        pages=bank_csv((ROOT/'payments.csv').read_bytes())
        self.docs=self.docs[:2]+[dict(role='payment',name='p.csv',pages=[p]) for p in pages]
        self.assertEqual(self.finding('Invoice vs paid')['status'],'Match')
        with self.assertRaises(ValueError):
            bank_csv(b'bad\n1')

    def test_vendor(self):
        self.change(2,'ABC Inc.', 'ABC Limited')
        self.assertEqual(self.finding('Payee')['status'],'Exception')

    def test_export(self):
        row=self.finding('Contract vs billed')
        history=[dict(row,revision=1,who='Test',time='2026-12-14',decision='Follow up',note='=1+1')]
        def book(rev):
            return load_workbook(io.BytesIO(workbook(dict(docs=self.docs,history=history,revision=rev))))
        wb=book(1)
        self.assertEqual(wb['Exceptions'].max_row,4)
        self.assertEqual(wb['Checks']['H2'].value,'Follow up')
        self.assertEqual(wb['Checks']['J2'].data_type,'s')
        self.assertTrue(wb['Checks']['G2'].hyperlink.location.startswith("'Evidence'!"))
        self.assertEqual(book(2)['Checks']['H2'].value,'Open')
