"""All checks of the course with one exit code.   python -X utf8 tools/check_all.py     (about 1 minute; build first)

Runs course_format, check_keys, check_units, check_later, terms, check_stress and check_answers, cuts their reports into single
lines (checker, unit, text), without the counts that change with every edit, and compares them with plan/accepted_reports.txt. Exit code 1: a line that is not there, or a check
that broke. Lines that are no longer reported are listed too.

    --update     writes the list again: new lines come in as "open", lines that are gone leave it

Column 4 of the list: "open" = known, nobody has judged it yet; "fine" = looked at, no mistake (column 5: why).
"""
import argparse
import ast
import collections
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build import BASE
from paths import LOOKUP, used

TOOLS = Path(__file__).resolve().parent
LIST = BASE / 'plan' / 'accepted_reports.txt'
HEAD = 'checker\tunit\ttext\tstate\treason'


def expand(text):
    """'few: [a, b]' -> 'few: a', 'few: b'; {'w': 'where'} -> 'w | where'. A new entry in a long list is a line of its own."""
    m = re.match(r'(.*?):? ?(\[.*\]|\{.*\})$', text)
    if m:
        try:
            value = ast.literal_eval(m[2])
            if isinstance(value, dict):
                return [f'{m[1]}: {k} | {v}' for k, v in value.items()]
            return [f'{m[1]}: {" ".join(map(str, v)) if isinstance(v, tuple) else v}' for v in value]
        except (ValueError, SyntaxError):
            pass
    return [text]


def cut(checker, out):
    """{(unit, text)} of one report; summaries and line numbers are left out."""
    found, unit = [], ''
    for line in out.splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        if checker in ('check_units', 'check_later'):
            if line.startswith('== '):
                unit = line.split()[1]
                continue
            text = line.strip()
            if text.startswith(('same LT True cyr in EN []', 'latin in RU', 'not used')):      # information, it changes with every edit
                continue
            if text.startswith('prefixed: '):
                found += [(unit, f'prefixed: {w}') for w in text.split()[1:]]
                continue
            for t in expand(text):
                ending = re.match(r'(?:UNKNOWN:|\?) (\w+) .*\|.*-\1\b', t)                      # "-esnis" as an ending, not a word
                if not ending:
                    found.append((unit, t))
        elif checker == 'check_keys':
            if m := re.match(r'(en|ru) (\w+) (.*)', line):
                found += [(m[2], f'{m[1]} {m[3]}')]
        elif checker == 'check_answers':
            if line.count('\t') >= 4:
                name, *rest = line.split('\t')
                found.append((name, ' '.join(rest)))
        elif m := re.match(r'\s*(\w+):\d+:? (.*)', line):                    # course_format, check_stress: unit:line text
            found.append((m[1], m[2]))
        elif checker == 'terms' and not line.startswith('cells to fix'):
            found.append(('', line.strip()))
    return {(u, re.sub(r'\s+', ' ', t)) for u, t in found}


def run(job):
    checker, *args = job
    p = subprocess.run([sys.executable, '-X', 'utf8', str(TOOLS / f'{checker}.py'), *args], capture_output=True, text=True, encoding='utf-8', cwd=BASE)
    broken = p.returncode not in (0, 1) or 'Traceback' in p.stderr
    return checker, cut(checker, p.stdout), f'{checker} {" ".join(args[:3])}: {p.stderr.strip()[-600:]}' if broken else ''


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--update', action='store_true')
    a = ap.parse_args()
    started = time.time()
    print(used() if LOOKUP.exists() else sys.exit(f'{LOOKUP}: no such dictionary'))
    late = sorted((p.stem for p in BASE.glob('*/source/*.txt') if p.stem[0] == 'u' and p.stem > 'u20' or p.stem[:2] == 'cp' and int(p.stem[2:]) > 5),
                  key=lambda s: int(s[1:]) if s[0] == 'u' else 4 * int(s[2:]))
    size = -(-len(late) // 6)                                        # neighbours share most word forms: one process for each stretch
    jobs = [('check_later', *late[i:i + size]) for i in range(0, len(late), size)]
    jobs += [(c,) for c in ('course_format', 'check_keys', 'check_units', 'terms', 'check_stress')]
    with ThreadPoolExecutor(6) as pool:
        done = list(pool.map(run, jobs))
    done.append(run(('check_answers',)))                             # uses all cores itself
    now = {(c, u, t) for c, some, _ in done for u, t in some}
    broken = [b for *_, b in done if b]
    listed = {}
    if LIST.exists():
        for line in LIST.read_text(encoding='utf-8').splitlines()[1:]:
            c, u, t, state, *reason = line.split('\t')
            listed[c, u, t] = state, ''.join(reason)
    new, gone = sorted(now - listed.keys()), sorted(listed.keys() - now)
    for title, some in (('NEW', new), ('no longer reported', gone)):
        for row in some:
            print(f'{title}: ' + '\t'.join(row))
    for b in broken:
        print('BROKEN:', b)
    if a.update and not broken:
        rows = {**{k: ('open', '') for k in new}, **{k: v for k, v in listed.items() if k in now}}
        LIST.write_text('\n'.join([HEAD, *('\t'.join([*k, *rows[k]]).rstrip('\t') for k in sorted(rows))]) + '\n', encoding='utf-8', newline='\n')
        new, listed = [], rows
    state = collections.Counter(v[0] for k, v in listed.items() if k in now)
    print(f'{len(new)} new, {len(gone)} no longer reported; known: {state["open"]} open, {state["fine"]} fine; {time.time() - started:.0f} s')
    return 1 if new or broken else 0


if __name__ == '__main__':
    sys.exit(main())
