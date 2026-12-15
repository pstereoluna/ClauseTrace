"""Import locally, retaining page boundaries and raw extraction for review."""
import io
import json
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIMIT = 20 * 1024 * 1024


def word_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as doc:
            part = doc.getinfo('word/document.xml')
            if part.file_size > 5_000_000:
                raise ValueError('Word document is too large.')
            content = doc.read(part)
            if b'<!DOCTYPE' in content or b'\0' in content:
                raise ValueError('Unsupported Word XML.')
            root = ET.fromstring(content)
            return '\n'.join(''.join(t.text or '' for t in p.iterfind('.//{*}t'))
                             for p in root.iterfind('.//{*}p'))
    except (zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError) as exc:
        raise ValueError('Cannot read DOCX. Try exporting as PDF.') from exc


def unwrap(text):
    lines = []
    for part in text.splitlines():
        line = part.strip()
        if not line:
            continue
        if (lines and not re.search(r'[.!?;:]$', lines[-1])
                and not re.match(r'^(?:[•§]|\d+[.)]|\([a-z0-9]+\))', line)
                and len(lines[-1]) + len(line) < 1800):
            lines[-1] += ' ' + line
        else:
            lines.append(line)
    return '\n'.join(lines)


def load_document(data, kind):
    if not 0 < len(data) <= LIMIT:
        raise ValueError('Choose a nonempty document up to 20 MB.')
    if kind in ('txt', 'docx'):
        text = word_text(data) if kind == 'docx' else data.decode('utf-8-sig')
        pages = [dict(page=None, method=kind.upper(), text=text)]
    elif kind in ('pdf', 'png', 'jpg', 'jpeg', 'heic'):
        proc = subprocess.run([str(ROOT / 'importer')], input=data,
                              capture_output=True, timeout=240)
        if proc.returncode:
            raise ValueError(proc.stderr.decode(errors='replace')[:120]
                             if proc.returncode == 2 else 'Unable to read this document.')
        pages = json.loads(proc.stdout)
    else:
        raise ValueError('Unsupported file type.')
    if not any(p['text'].strip() for p in pages):
        raise ValueError('No readable text. Try a clearer scan or a text PDF.')
    for page in pages:
        source = page['text']
        page['original'] = source
        if kind not in ('txt', 'docx'):
            page['text'] = unwrap(source)
    return pages
