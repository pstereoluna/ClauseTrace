"""Reconcile one USD contract against invoices and receipts. No model arithmetic."""
import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

LABELS = {
    'vendor': r'vendor|supplier|payee|counterparty',
    'invoice': r'invoice(?:\s*(?:id|number|no\.?|#))?',
    'payment': r'payment id|transaction id|reference',
    'amount': r'contract (?:amount|value|total)|invoice (?:amount|total)|amount paid|amount due|payment amount|total(?: amount)?|amount',
    'period': r'service period|billing period|period of service',
    'issued': r'invoice date|date issued',
    'paid': r'payment date|paid on|date paid',
}
ROLES = ('contract', 'invoice', 'payment')
NAMES = dict(vendor='Vendor', invoice='Invoice ID', payment='Payment ID', amount='Amount',
             period='Service period', issued='Invoice date', paid='Payment date', terms='Net days')
FIELDS = dict(contract=['vendor','amount','period','terms'],
              invoice=['invoice','vendor','amount','period','issued'],
              payment=['invoice','payment','vendor','amount','paid'])


def bank_csv(data):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    headers = ['Payment ID', 'Invoice ID', 'Payee', 'Amount', 'Payment date']
    if sorted(reader.fieldnames or []) != sorted(headers):
        raise ValueError('Expected CSV columns: ' + ', '.join(headers))
    pages = []
    for i, row in enumerate(reader, 2):
        if None in row or any(v is None or len(v.splitlines()) > 1 for v in row.values()):
            raise ValueError(f'Invalid CSV row {i}')
        text = '\n'.join(k + ': ' + row[k] for k in headers)
        pages.append(dict(page=i, method='CSV row', original=text, text=text))
        if len(pages) > 100:
            raise ValueError('Split CSV into batches of 100 payments or fewer.')
    if not pages:
        raise ValueError('Empty CSV.')
    return pages


def parse(key, value):
    if key == 'amount':
        m = re.fullmatch(r'(?:USD\s*|\$\s*)?(\d{1,12}|\d{1,3}(?:,\d{3}){1,3})(?:\.(\d\d?))?(?:\s*USD)?', value, re.I)
        if m:
            return Decimal(m[1].replace(',', '') + '.' + (m[2] or '00'))
        return None
    if key == 'terms':
        m = re.fullmatch(r'(?:payment terms?\s*:?\s*)?net\s+(\d{1,3})(?:\s+days)?\.?|(?:payment (?:is )?due|invoices? (?:must be paid|are payable)) within (\d{1,3}) (?:calendar )?days (?:of|from|after) (?:the )?invoice date\.?', value, re.I)
        return int(m[1] or m[2]) if m else None
    if key in ('issued', 'paid', 'period'):
        try:
            dates = [date.fromisoformat(x) for x in re.split(r'\s+(?:to|through|–|-)\s+', value, flags=re.I)]
            if key == 'period':
                return tuple(dates) if len(dates) == 2 and dates[0] <= dates[1] else None
            return dates[0] if len(dates) == 1 else None
        except ValueError:
            return None
    return ' '.join(value.split()).casefold() or None


def display(value):
    if value is None:
        return 'Unconfirmed'
    if isinstance(value, Decimal):
        return f'USD {value:,.2f}'
    if isinstance(value, tuple):
        return ' to '.join(map(str, value))
    return str(value)


def reconcile(docs):
    if not isinstance(docs, list) or len(docs) > 150:
        raise ValueError('Use at most 150 records.')
    groups = {r: [] for r in ROLES}
    evidence, rows = [], []
    for n, doc in enumerate(docs, 1):
        role = doc['role']
        if role not in groups:
            raise ValueError('Unknown document type.')
        rec = dict(ref=f'D{n:02}', name=doc['name'], facts={})
        groups[role].append(rec)
        candidates = defaultdict(list)
        for page in doc['pages']:
            for line_no, text in enumerate(page['text'].splitlines(), 1):
                text = text.strip()
                for key in FIELDS[role]:
                    if key == 'terms':
                        if not re.search(r'\bnet\s*\d|payment terms?|(?:due|paid|payable).*days', text, re.I):
                            continue
                        value = text
                    else:
                        match = re.fullmatch('(?:' + LABELS[key] + r')\s*[:=]\s*(.+)', text, re.I)
                        if not match:
                            continue
                        value = match[1].strip()
                    e = dict(id=f'E{len(evidence)+1:03}', doc=rec['ref'], name=rec['name'],
                             role=role, field=NAMES[key], page=page['page'], line=line_no,
                             method=page['method'], text=text, edited=page['text'] != page['original'])
                    evidence.append(e)
                    candidates[key].append((parse(key, value), e['id']))
        for key in FIELDS[role]:
            options = candidates[key]
            vals = {v for v, _ in options}
            rec['facts'][key] = [eid for _, eid in options]
            rec[key] = next(iter(vals)) if len(vals) == 1 else None
    if len(groups['contract']) != 1 or not groups['invoice']:
        raise ValueError('Load one contract and at least one invoice.')
    c, invoices, payments = groups['contract'][0], groups['invoice'], groups['payment']
    inv_count = Counter(i['invoice'] for i in invoices if i['invoice'])
    pay_count = Counter(p['payment'] for p in payments if p['payment'])

    def add(title, expected, actual, refs, outcome=None, detail=''):
        status = outcome or ('Review' if expected is None or actual is None else
                             'Match' if expected == actual else 'Exception')
        ids = [eid for rec, keys in refs for key in keys.split() for eid in rec['facts'][key]]
        scope = ', '.join(dict.fromkeys(rec['ref'] for rec, _ in refs))
        basis = (title, scope, display(expected), display(actual), status, ids)
        rows.append(dict(id=hashlib.sha256(repr(basis).encode()).hexdigest()[:16],
                         title=title, expected=display(expected), actual=display(actual),
                         status=status, detail=detail, evidence=ids, scope=scope))

    unique = all(i['invoice'] and inv_count[i['invoice']] == 1 for i in invoices)
    total = sum(i['amount'] for i in invoices) if unique and all(i['amount'] is not None for i in invoices) else None
    delta = total - c['amount'] if total is not None and c['amount'] is not None else None
    add('Contract vs billed', c['amount'], total, [(c,'amount')]+[(i,'invoice amount') for i in invoices],
        detail=f'Billed less contract: {display(delta)}' if delta is not None else 'Check invoice IDs and amounts.')
    linked = defaultdict(list)
    for p in payments:
        valid = p['payment'] and pay_count[p['payment']] == 1
        known = inv_count[p['invoice']] == 1
        if not valid or not known:
            add('Payment link', 'Unique payment and invoice IDs', p['payment'], [(p,'payment invoice amount')],
                'Exception' if p['payment'] and p['invoice'] else 'Review',
                'Missing, duplicate or unmatched reference. Verify before relying on totals.')
        if known:
            linked[p['invoice']].append(p)
    for i in invoices:
        if not i['invoice'] or inv_count[i['invoice']] != 1:
            add('Invoice reference', 'Unique invoice ID', i['invoice'], [(i,'invoice')],
                'Exception' if i['invoice'] else 'Review')
        for key in ('vendor','period'):
            add(NAMES[key], c[key], i[key], [(c,key),(i,key)])
        ps = linked[i['invoice']]
        for p in ps:
            add('Payee', c['vendor'], p['vendor'], [(c,'vendor'),(p,'vendor invoice')])
        ok = ps and all(p['payment'] and pay_count[p['payment']] == 1 and p['amount'] is not None for p in ps)
        paid = sum(p['amount'] for p in ps) if ok else None
        add('Invoice vs paid', i['amount'], paid, [(i,'invoice amount')]+[(p,'invoice payment amount') for p in ps],
            detail='No linked payment.' if not ps else '')
        due = None
        if i['issued'] and c['terms'] is not None:
            try:
                due = i['issued'] + timedelta(days=c['terms'])
            except OverflowError:
                pass
        settled = None
        if ok and paid == i['amount'] and all(p['paid'] and i['issued'] and p['paid'] >= i['issued'] for p in ps):
            settled = max(p['paid'] for p in ps)
        late = (settled - due).days if settled and due else None
        add('Settlement deadline', due, settled, [(c,'terms'),(i,'invoice issued amount')]+[(p,'payment paid amount') for p in ps],
            'Review' if late is None else 'Exception' if late > 0 else 'Match',
            'Check terms, dates and settlement.' if late is None else f'{late} days late' if late > 0 else 'Paid by due date')
    return dict(rows=rows, evidence=evidence)
