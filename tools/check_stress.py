"""Compares the stress marks of the word lists with the dictionary, by headword and verb form.

Usage: python -X utf8 tools/check_stress.py [--db FILE]
Writes plan/stress_report.tsv (every form that does not agree). Exit code 1 when a form contradicts the dictionary, or
one of the two rules below, and is not in plan/stress_accepted.tsv (unit, form, reason).

Rules that need no dictionary:
  root        a verb and its prefixed partner have the root accent in the same place and tone in the past (šė́rė, pašė́rė)
  retraction  a prefixed primary verb with -ė in the past and a tilde or grave on the root draws the stress to the prefix
              (pàrnešė); the prefix per- always has the stress
"""
import argparse
import collections
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

BOOK = Path(__file__).resolve().parents[1]
MARKS = {'\u0300', '\u0301', '\u0303'}
PREFIXES = ('apsi', 'atsi', 'įsi', 'išsi', 'nusi', 'pasi', 'parsi', 'persi', 'prasi', 'prisi', 'susi', 'užsi',
            'api', 'ati', 'apy', 'ap', 'at', 'į', 'iš', 'nu', 'pa', 'par', 'per', 'pra', 'pri', 'su', 'už')
SUFFIXED = ('yti', 'ėti', 'oti', 'uoti', 'inti', 'enti', 'auti')
BAD = ('disagree', 'root differs', 'retraction expected')


def nfc(s):
    return unicodedata.normalize('NFC', s)


def split(form):
    """'pašė́rė' -> ('pašėrė', 3, acute): the plain word, the index of the stressed letter (None without a mark), the mark."""
    out, where, mark = [], None, None
    for c in unicodedata.normalize('NFD', form):
        if c in MARKS:
            where, mark = len(out) - 1, c
        elif unicodedata.combining(c):
            if c == '\u0307' and out[-1][-1] in 'iIjJ\u0328':          # the extra dot of a stressed i
                continue
            out[-1] += c
        else:
            out.append(c)
    return nfc(''.join(out)), where, mark


def entries(path):
    """(line number, [forms]) of the word list. Unit 1 has another format: the bold cells of its word tables."""
    lines = path.read_text(encoding='utf-8').splitlines()
    if path.suffix == '.md':
        for n, line in enumerate(lines, 1):
            if line.startswith('## ') and n > 5 and 'слов' not in line:
                return
            m = re.match(r'^\| (.*?) \|', line)
            for word in re.findall(r'\*\*(.+?)\*\*', m[1]) if m else []:
                yield n, [word.strip()]
        return
    inside = False
    for n, line in enumerate(lines, 1):
        if line in ('WORDS', 'ENDWORDS'):
            inside = line == 'WORDS'
        elif inside and line.strip() and not line.startswith('G '):
            head = re.sub(r'\(E\d+\)', '', line.split('|')[0])
            yield n, [f.strip() for f in re.split('[,:]', head) if f.strip()]


class Dictionary:
    def __init__(self, path):
        self.db = sqlite3.connect(f'file:{Path(path).as_posix()}?mode=ro', uri=True)

    def lemmas(self, word):
        return self.db.execute('select id, pos, stressed from lemma where word in (?, ?)', (word, word.lower())).fetchall()

    def adjective(self, head):
        """blõgas, blogà: the second form is the feminine, not a word of its own."""
        return any(pos in ('adj', 'num', 'pron') for _, pos, _ in self.lemmas(head))

    def verdict(self, form, kind, head):
        """(verdict, the dictionary's stress)"""
        plain, where, _ = split(form)
        if where is None:
            return 'no mark', ''
        lemmas = [x for x in self.lemmas(head) if kind == 'head' or (x[1] == 'verb') == (kind[0] == 'p')]
        if not lemmas:
            return 'lemma missing', ''
        sure, unsure = set(), set()
        for ident, pos, stressed in lemmas:
            if kind != 'head':
                for s, certain in self.db.execute('select stressed, certain from form where lemma_id = ? and slot like ? '
                                                  'and form = ? and stressed is not null', (ident, kind, plain.lower())):
                    (sure if certain else unsure).add(nfc(s).lower())
            elif stressed:
                sure.add(nfc(stressed).lower())
        shown = ' '.join(sorted(sure or unsure))
        same = split(form.lower())
        if sure:
            return 'agree' if same in map(split, sure) else 'disagree', shown
        return ('uncertain' if unsure else 'none'), shown


def rules(verbs):
    """{(unit, line, form): (verdict, what is expected)} for {infinitive: (unit, line, past form)}."""
    out = {}
    for inf, (unit, line, past) in verbs.items():
        word, where, mark = split(past.lower())
        if where is None:
            continue
        for prefix in PREFIXES:
            stem = inf[len(prefix):]
            if not inf.startswith(prefix) or len(stem) < 4:
                continue
            simple = verbs.get(stem) or verbs.get(stem + 's')
            if simple:
                w, at, m = split(simple[2].lower())
                if at is not None and word == prefix + w and where >= len(prefix) and (where - len(prefix), mark) != (at, m):
                    out[unit, line, past] = 'root differs', f'{simple[2]} ({simple[0]})'
                    if simple[0] == unit:
                        out.setdefault(simple, ('root differs', f'{past} ({unit})'))
        yield_to = next((p for p in sorted(PREFIXES, key=len, reverse=True) if inf.startswith(p) and len(inf) - len(p) >= 4), None)
        if yield_to and word.endswith(('ė', 'ėsi')) and not inf.removesuffix('s').endswith(SUFFIXED):
            root = len(yield_to)
            last = len(word) - (3 if word.endswith('ėsi') else 1)
            acute = mark == '\u0300' and re.match('[lmnr][^aeiouyąęėįųū]', word[where + 1:])        # jùngė: ùn is an acute
            if root <= where < last and not acute and (mark in '\u0300\u0303' or yield_to.startswith('per')):
                out.setdefault((unit, line, past), ('retraction expected', f'stress on {yield_to}-'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=BOOK.parent / 'tutor_model' / 'lookup.sqlite')
    ap.add_argument('--book', type=Path, default=BOOK, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not Path(a.db).exists():
        sys.exit(f'{a.db}: no such dictionary')
    book, dictionary = a.book, Dictionary(a.db)
    accepted_file = book / 'plan' / 'stress_accepted.tsv'
    accepted = {tuple(nfc(x) for x in line.split('\t')[:2]) for line in accepted_file.read_text(encoding='utf-8').splitlines()[1:]
                if line.strip()} if accepted_file.exists() else set()
    rows, verbs, phrases, forms_seen = [], {}, 0, 0
    for path in [book / 'A1' / 'ru' / 'u01.md', *sorted(book.glob('*/source/u*.txt'))]:
        for line, forms in entries(path):
            if ' ' in forms[0]:
                phrases += 1
                continue
            head = split(forms[0])[0]
            verb = len(forms) > 1 and head.endswith(('ti', 'tis'))
            if verb and len(forms) == 3:
                verbs.setdefault(head, (path.stem, line, forms[2]))
            for k, form in enumerate(forms):
                kind = 'head' if not k else ('pres.3', 'past.3')[k - 1] if verb and len(forms) < 4 else 'pres.%' if verb else 'f.sg.nom' if dictionary.adjective(head) else 'head'
                if ' ' in form or form.startswith('-') or len(re.findall('[aeiouyąęėįųū]+', split(form)[0].lower())) < 1:
                    continue
                forms_seen += 1
                rows.append([path.stem, line, forms[0], form, kind, *dictionary.verdict(form, kind, split(form)[0] if kind == 'head' else head)])
    extra = rules(verbs)
    for r in rows:
        if (r[0], r[1], r[3]) in extra and r[5] != 'disagree':
            r[5], r[6] = extra[r[0], r[1], r[3]][0], ' '.join(filter(None, (r[6], extra[r[0], r[1], r[3]][1])))
    count = collections.Counter(r[5] for r in rows)
    print(f'{forms_seen} forms, {phrases} phrases left out:', ', '.join(f'{k} {n}' for k, n in count.most_common()))
    bad = [r for r in rows if r[5] in BAD]
    new = [r for r in bad if (nfc(r[0]), nfc(r[3])) not in accepted]
    for r in new:
        print(f'  {r[0]}:{r[1]} {r[3]}  {r[5]}: {r[6]}')
    print(f'{len(new)} to decide, {len(bad) - len(new)} accepted before')
    with open(book / 'plan' / 'stress_report.tsv', 'w', encoding='utf-8', newline='\n') as f:
        f.write('unit\tline\tentry\tform\tkind\tverdict\tdictionary\n')
        f.writelines('\t'.join(map(str, r)) + '\n' for r in rows if r[5] != 'agree')
    return 1 if new else 0


if __name__ == '__main__':
    sys.exit(main())
