"""The grammar checker of the tutor on every Lithuanian sentence of the units and checkpoints: dialogues, texts, examples, exercises.

Usage: python -X utf8 tools/check_grammar.py [--jobs 4]        (2 to 5 minutes, no model)
Prints one line per finding: unit, rule, the word, the proposal, the sentence. check_answers.py checks the answer keys; here they
are left out, and so are the exercises whose sentences are wrong on purpose ("find and correct"). Judged findings are in
plan/accepted_reports.txt (tools/check_all.py).
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import course_format as cf
from build import BASE
from paths import TUTOR

ON_PURPOSE = re.compile(r'справьте|шибк|mistake|correct', re.I)
LITHUANIAN = re.compile(r'[ąčęėįšųūž]|\b(yra|ir|su|ne|aš|tu|jis|ji|mes|ar|kas|kur)\b')


def clean(text):
    return re.sub(r'\s+', ' ', re.sub(r'\*+|`|\(E\d?\)', '', text)).strip()


def sentences(source):
    """Every whole Lithuanian sentence of a source once; table cells and the parts around arrows and dashes are texts of their own."""
    body, found, skip = cf.side(source.partition('## {Ответы')[0], 0), {}, False
    for line in body.split('\n'):
        if line.startswith(('EX', '##', '**')):
            skip = bool(ON_PURPOSE.search(line))
        if skip:
            continue
        for cell in re.split(r'\||→|—|·', line):
            for s in re.split(r'(?<=[.!?])\s+', clean(re.sub(r'^\s*(?:\d+[.)]?|[-–•])\s+', '', cell))):
                if len(s.split()) > 2 and s[-1] in '.!?' and not re.search('[А-Яа-яЁё_/()…]', s) and LITHUANIAN.search(s.lower()):
                    found[s] = True
    return list(found)


def findings(rows, jobs):
    """[(unit, rule, wrong, proposal, sentence)] of rows [(unit, sentence)]."""
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / 'in.jsonl', Path(d) / 'out.jsonl'
        src.write_text(''.join(json.dumps({'id': u, 'text': s}, ensure_ascii=False) + '\n' for u, s in rows), encoding='utf-8')
        p = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(TUTOR / 'scripts' / 'check_cli.py'), 'check', '--in', str(src), '--out', str(out), '--jobs', str(jobs)],
                           capture_output=True, text=True, encoding='utf-8')
        if p.returncode:
            raise RuntimeError(f'the grammar checker failed: {(p.stderr or p.stdout).strip()[-500:]}')
        results = [json.loads(line) for line in out.read_text(encoding='utf-8').splitlines()]
    return [(u, f['rule'], f['wrong'], '/'.join(f['fix']) or '?', s) for (u, s), r in zip(rows, results, strict=True) for f in r['flags']]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    rows = [(p.stem, s) for p in sorted(BASE.glob('*/source/*.txt')) for s in sentences(p.read_text(encoding='utf-8'))]
    if len(rows) < 5000:
        sys.exit(f'only {len(rows)} sentences found: the sources have another form')
    found = findings(rows, a.jobs)
    for row in found:
        print('\t'.join(row))
    print(f'{len(rows)} sentences, {len(found)} findings', file=sys.stderr)
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
