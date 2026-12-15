"""Local evidence checks and interactive contract review."""
import json
import re
import subprocess
import sys
from pathlib import Path
from audit import bank_csv, reconcile
from documents import load_document, LIMIT
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path(__file__).resolve().parent
TOPICS = {
    'payment': r'\b(?:pay\w*|invoic\w*)\b',
    'automaticRenewal': r'\b(?:renew\w*|extend\w*)\b',
    'optionalExtension': r'\b(?:extend\w*|extension|renew\w*)\b',
    'termination': r'\b(?:terminat\w*|cancel\w*)\b',
}
DAYS = re.compile(r'(?<![\w.,+-])(\d{1,5})\)?[ -]+(?:(calendar|business|working) +)?days?\b', re.I)
NEGATED = re.compile(r"\b(?:no|never|not|without|except|excluding|waived)\b|n['’]t\b", re.I)


def check(source, raw):
    def result(status, reason, **fields):
        return dict(source=source, status=status, reason=reason, **fields)

    def hold(reason):
        return result('review', reason)

    if not isinstance(raw, dict) or set(raw) != {'topic', 'days', 'evidence'}:
        return hold('Missing or malformed model response')
    topic, days, quote = raw['topic'], raw['days'], raw['evidence']
    if (not isinstance(topic, str) or type(days) is not int or days < 0
            or not isinstance(quote, str)):
        return hold('Invalid field types')
    matches = DAYS.findall(source)
    hits = {k for k, v in TOPICS.items() if re.search(v, source, re.I)}
    if topic == 'other' and not hits and not matches and days == 0:
        return result('other', 'No target deadline detected')
    if topic not in hits:
        return hold('Topic unsupported or omitted')
    if NEGATED.search(source):
        return hold('Possible negation or exception')
    if len(matches) > 1 or ('payment' in hits and len(hits) > 1):
        return hold('Multiple terms or deadlines')
    if not days or not matches:
        return hold('No explicit numeric deadline')
    if not quote.strip() or quote not in source:
        return hold('Quote absent from original text')
    if matches != DAYS.findall(quote) or int(matches[0][0]) != days:
        return hold('Day count does not match the quoted text')
    if topic == 'automaticRenewal' and not (
            re.search('automatic', source, re.I) and re.search('notice', source, re.I)):
        return hold('Check renewal mechanics')
    if topic == 'optionalExtension' and re.search('automatic', source, re.I):
        return hold('Check extension type')
    unit = (matches[0][1].lower() + ' days').strip()
    flag = (topic == 'payment' and days > 30) or topic == 'automaticRenewal'
    return result('flag' if flag else 'matched',
                  'Payment exceeds 30 days' if flag and topic == 'payment' else
                  'Check opt-out window' if flag else 'Source and day count match',
                  topic=topic, days=days, unit=unit, evidence=quote)


def live(lines):
    proc = subprocess.run([str(ROOT / 'extract')], input='\n'.join(lines) + '\n',
                          capture_output=True, text=True, timeout=180, check=True)
    rows = proc.stdout.splitlines()
    if len(rows) != len(lines):
        raise ValueError('Unexpected model output count')
    for row in rows:
        try:
            yield json.loads(row)
        except ValueError:
            yield None


def review(text, infer=live):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if not 1 <= len(lines) <= 24 or max(map(len, lines)) > 1800:
        raise ValueError('Use 1–24 clauses, up to 1,800 characters per line.')
    return [check(s, r) for s, r in zip(lines, infer(lines), strict=True)]


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', kind if 'spreadsheetml' in kind else kind + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ('/', '/audit', '/audit.js', '/demo.json', '/payments.csv'):
            file, kind = {'/audit.js': ('audit.js','text/javascript'), '/demo.json': ('demo.json','application/json'),
                          '/payments.csv': ('payments.csv','text/csv')}.get(self.path, ('audit.html','text/html'))
            self.reply(200, (ROOT / file).read_bytes(), kind)
        elif self.path == '/clauses':
            self.reply(200, (ROOT / 'index.html').read_bytes(), 'text/html')
        elif self.path == '/sample':
            self.reply(200, (ROOT / 'example.txt').read_bytes(), 'text/plain')
        else:
            self.send_error(404)

    def do_POST(self):
        host = '127.0.0.1:8765'
        upload = self.path.startswith('/import/')
        mime = 'application/octet-stream' if upload else 'application/json'
        if ((not upload and self.path not in ('/review','/audit','/workpaper')) or self.headers.get('Host') != host
                or self.headers.get('Origin') != 'http://' + host
                or self.headers.get('Content-Type') != mime):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if upload:
                if not 0 < size <= LIMIT:
                    raise ValueError('Choose a nonempty document up to 20 MB.')
                raw = self.rfile.read(size)
                pages = bank_csv(raw) if self.path == '/import/csv' else load_document(raw, self.path[8:])
                return self.reply(200, json.dumps(pages).encode())
            if not 0 < size <= (200000 if self.path == '/review' else 4000000):
                raise ValueError('Upload a smaller file.')
            data = json.loads(self.rfile.read(size))
            if self.path == '/audit':
                return self.reply(200, json.dumps(reconcile(data)).encode())
            if self.path == '/workpaper':
                try:
                    from workbook import workbook
                except ImportError:
                    raise ValueError('Install openpyxl to enable Excel export.')
                return self.reply(200, workbook(data), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            if not isinstance(data, str):
                raise ValueError('Expected plain text.')
            self.reply(200, json.dumps(review(data)).encode())
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
            self.reply(400, json.dumps(str(exc)).encode())
        except (OSError, subprocess.SubprocessError):
            self.reply(503, b'"Check both Swift binaries and Apple Intelligence, or try fewer pages."')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        print(json.dumps(review(Path(sys.argv[1]).read_text()), indent=2))
    else:
        print('Open http://127.0.0.1:8765', flush=True)
        HTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
