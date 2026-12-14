"""Replay saved on-device outputs. Does not invoke the model."""
import json
from review import ROOT, check


def replay():
    lines = (ROOT / 'cases.txt').read_text().splitlines()
    raw = (ROOT / 'raw.jsonl').read_text().splitlines()
    return [check(s, json.loads(r)) for s, r in zip(lines, raw, strict=True)]


if __name__ == '__main__':
    for i, row in enumerate(replay(), 1):
        print(i, row['status'], row.get('days', '-'), row['reason'])
