"""Are the answer keys right? Checks them with the dictionary's form tables and with the grammar checker of the tutor.

Usage: python -X utf8 tools/check_answers.py [--tutor FOLDER] [u05 ...]
Writes plan/answers_report.tsv (unit, exercise, item, rule, verdict, text). Exit code 1 when a failure is not in
plan/answers_accepted.tsv (unit, exercise, item, rule, reason).

  hint     "Aš … kasos. (ieškoti)", "daug + lėkštė → …": the answer is a form of the word given
  choice   "daug žmonės / žmonių": the answer is one of the options; the checker finds nothing in the sentence with it,
           and something in the sentence with the other option
  mistake  the checker finds something in the faulty sentence and nothing in the corrected one
  order    the answer has the words of the item
Failures are: an answer that is no form of the word, that is no option, or has other words, and a correct sentence in
which the checker finds a mistake. "missed" (the checker does not see the mistake) says nothing about the key.
The checker's own false alarms are measured on the dialogues first.
"""
import argparse
import collections
import re
import sqlite3
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import course_format as cf
from build import BASE, root
from paths import TUTOR

FAILS = ('not a form of the hint', 'not an option', 'other words', 'answer flagged')
WORD = re.compile(r'[^\W\d_]+(?:-[^\W\d_]+)*')
NEW = ['unit', 'exercise', 'item', 'rule', 'verdict', 'text']


def low(text):
    """Lower case without stress marks; ė, ų, š keep theirs."""
    text = unicodedata.normalize('NFD', text)
    return unicodedata.normalize('NFC', re.sub('[\u0300\u0301\u0303]', '', text)).lower()


def words(text):
    return WORD.findall(low(text))


def bold(text):
    return ' '.join(re.findall(r'\*\*(.+?)\*\*', text)).strip()


def items(title, numbered_lines, block):
    """{number: raw text} of an exercise: its numbered lines, or '1 **…** 2 **…**' inside the title and the text."""
    if numbered_lines:
        return dict(numbered_lines)
    text = re.sub(r'\s+', ' ', cf.side(' '.join([title, *block]), 1))
    return {int(a): b for a, b in re.findall(r'(?:^|\s)(\d+) (\*\*.+?)(?=\s\d+ \*\*|$)', text)}


def hint_of(text):
    """(the text with one gap or None, the word given) of a fill-in item, or None."""
    text = cf.side(text, 1)
    if text.count('…') != 1:
        return None
    m = re.search(r'\(([^()]*)\)', text)
    if m and re.search(r'…', bold(text)):
        given = low(m[1]).strip('* .')
        return (bold(re.sub(r'\([^()]*\)', '', text)), given) if WORD.fullmatch(given) else None
    m = re.fullmatch(r'(?:\*\*(.+?)\*\* \+ )?(.+?) → …\.?', text.strip())
    if m and m[1]:
        given = low(m[2]).strip('* .')
        return (f'{m[1]} …', given) if WORD.fullmatch(given) else None


PREPOSITIONS = set('į iš su be po per prie prieš už nuo iki ant apie pas pro dėl tarp virš šalia pagal ties link'.split())


def options_of(text):
    """[(option, its sentences)] of a choice item: 'Perku penki / penkis bananus.' A preposition before the options may
    belong to the first one only ('yra į dešinę / dešinėje'): the others then have a second sentence without it."""
    text = bold(cf.side(text, 1))
    parts = re.split(r' ?/ ?', text)
    if len(parts) < 2 or '…' in text or '→' in text:
        return []
    first, *middle, last = parts
    head, tail = first.split(), last.split()
    if not head or not tail or any(len(m.split()) != 1 for m in middle):
        return []
    end = re.search(r'[.?!]$', tail[0])                       # "… obuolius." : the stop belongs to the sentence
    given = [head[-1], *middle, tail[0].rstrip('.?!')]
    stop = end[0] if end and len(tail) == 1 else ''
    starts = [head[:-1]] + ([head[:-2]] if len(head) > 1 and low(head[-2]) in PREPOSITIONS else [])
    return [(o, [' '.join([*start, o, *tail[1:]]) + stop for start in (starts if k else starts[:1])]) for k, o in enumerate(given)]


def chosen(sentence, option, answer):
    """The answer is the option, the sentence, or a part of the sentence with the option in it."""
    a, s, o = words(answer), words(sentence), words(option)
    return a == o or set(o) <= set(a) and any(s[i:i + len(a)] == a for i in range(len(s)))


def ordered(text):
    text = re.sub(r' \([^()]*\)', '', text)
    return sorted(words(bold(text) or text))


def in_order(item, answer):
    """The answer, or each of its alternatives ('Kur pietauja Eglė? Kur Eglė pietauja?'), has the words of the item."""
    answer = re.sub(r' \([^()]*\)', '', answer)
    return any(all(sorted(words(p)) == ordered(item) for p in parts) for parts in
               ([bold(answer) or answer], re.findall(r'[^.?!]+[.?!]?', bold(answer) or answer)))


class Tables:
    def __init__(self, tutor):
        self.db = sqlite3.connect(f'file:{(tutor / "lookup.sqlite").as_posix()}?mode=ro', uri=True)
        self.saved = {}

    def forms(self, given):
        """All forms of the word given: a headword, or a plural like 'svogūnai'; empty when the dictionary has none."""
        if given not in self.saved:
            ids = {i for i, in self.db.execute('select id from lemma where word in (?, ?)', (given, given.capitalize()))}
            ids |= {i for i, in self.db.execute("select lemma_id from form where form = ? and (slot like '%nom' or slot = 'inf')", (given,))}
            found = {low(f) for i in ids for f, in self.db.execute('select form from form where lemma_id = ?', (i,))}
            if not found and given.startswith('ne'):                  # nepirkti: the forms of pirkti
                found = {'ne' + f for f in self.forms(given[2:])}
            self.saved[given] = found | {given} if found else found
        return self.saved[given]

    def is_form(self, answer, given):
        forms = self.forms(given)
        prefixes = ('', 'ne', 'te', 'be', 'nebe')
        return any(answer == p + f for p in prefixes for f in forms if answer.endswith(f))


def key_words(sentence, answer, given, tables):
    """The words of the key that fill the gap: the key is the whole sentence or phrase, or only the missing part."""
    before, after = (words(x) for x in sentence.split('…'))
    key = words(answer)
    if before and key[:len(before)] == before: key = key[len(before):]
    if after and key[-len(after):] == after: key = key[:-len(after)]
    return key


def check_unit(name, text, tables, check):
    unit, out = cf.parse(text), []
    answers = unit.get('answers', {})
    todo = []
    for body in unit['steps'].values():
        for number, (title, numbered_lines, block) in cf.exercises(body)[0].items():
            keys = cf.numbered(answers.get(str(number), ''))
            todo += [(str(number), cf.side(title, 1), n, t, keys[n]) for n, t in items(title, numbered_lines, block).items() if n in keys]
    keys = cf.numbered(answers.get('test', ''))
    for n, cell in re.findall(r'(?m)^\| (\d+) \| (.*?) \| \d \| .* \|$', unit['steps'].get(6, '')):
        if int(n) in keys: todo.append(('test', 'test', int(n), cell, keys[int(n)]))

    def say(ex, n, rule, verdict, detail): out.append((name, ex, n, rule, verdict, detail))

    for ex, title, n, raw, key in todo:
        text, answer = cf.side(raw, 1), bold(key)
        hint, options = hint_of(raw), options_of(raw)
        if hint and answer:
            sentence, given = hint
            detail = f'{text} => {answer}'
            if not tables.forms(given):
                say(ex, n, 'hint', 'hint not in the dictionary', detail); continue
            alternatives = [key_words(sentence, a, given, tables) for a in re.split(r' / |, arba | arba ', answer)]
            wrong = [a for a in alternatives if not any(tables.is_form(w, given) for w in a)]
            same = any(a == [given] for a in alternatives)
            say(ex, n, 'hint', FAILS[0] if wrong else 'answer equals hint' if same else 'ok', detail)
        elif ' / ' in text and '…' not in text and answer and len(words(answer)) > 2 and in_order(text, answer):
            say(ex, n, 'order', 'ok', f'{text} => {answer}')
        elif '** / **' in text and answer:                             # whole phrases to choose from
            say(ex, n, 'choice', 'missed' if answer in re.findall(r'\*\*(.+?)\*\*', text) else FAILS[1], f'{text} => {answer}')
        elif options and answer and 'in order' not in f'{title} {text}'.lower():
            right = [(o, some) for o, some in options if any(chosen(s, o, answer) for s in some)]
            detail = f'{text} => {answer}'
            if not right:
                say(ex, n, 'choice', FAILS[1], detail); continue
            found = min((check(s) for s in right[0][1]), key=len)
            verdict = FAILS[3] if found else 'ok' if all(all(map(check, some)) for o, some in options if (o, some) not in right) else 'missed'
            say(ex, n, 'choice', verdict, detail + (f' | {found}' if found else ''))
        elif ' / ' in text and '…' not in text and answer:
            say(ex, n, 'order', FAILS[2], f'{text} => {answer}')
        elif 'correct the mistake' in title and answer:
            found = check(answer)
            verdict = FAILS[3] if found else 'ok' if check(re.sub(r'\*\*', '', text)) else 'missed'
            say(ex, n, 'mistake', verdict, f'{text} => {answer}' + (f' | {found}' if found else ''))
    return out


def dialogues(text):
    """Sentences of the dialogues of step 2: they are right, so every finding is a false alarm."""
    body = cf.parse(text)['steps'].get(2, '')
    return [s for line in re.findall(r'(?m)^- \*\*(.+?)\*\*$', body) for s in re.split(r'(?<=[.?!]) ', line) if len(s.split()) > 2]


def work(job):
    """The rows of one unit, its number of dialogue sentences and the false alarms in them (one process per unit)."""
    name, tutor = job
    if str(tutor / 'scripts') not in sys.path: sys.path.append(str(tutor / 'scripts'))
    import grammar
    saved = {}

    def check(sentence):
        if sentence not in saved:
            saved[sentence] = '; '.join(f'{h["wrong"]} → {h["fix"][0] if h["fix"] else "?"}' for h in grammar.check(sentence))
        return saved[sentence]

    text = (root(name) / 'source' / f'{name}.txt').read_text(encoding='utf-8')
    some = dialogues(text)[::3]
    return check_unit(name, text, Tables(tutor), check), len(some), [(name, s, check(s)) for s in some if check(s)]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('units', nargs='*')
    ap.add_argument('--tutor', type=Path, default=TUTOR)
    args = ap.parse_args()
    names = args.units or sorted(p.stem for p in BASE.glob('*/source/u*.txt'))
    with ProcessPoolExecutor(8) as pool:
        done = list(pool.map(work, [(n, args.tutor) for n in names]))
    rows, said, false = [r for d in done for r in d[0]], sum(d[1] for d in done), [f for d in done for f in d[2]]
    accepted = BASE / 'plan' / 'answers_accepted.tsv'
    known = {tuple(l.split('\t')[:4]) for l in accepted.read_text(encoding='utf-8').splitlines()} if accepted.exists() else set()
    print(f'false alarms of the checker: {len(false)} of {said} dialogue sentences ({100 * len(false) / max(said, 1):.1f} %)')
    count = collections.Counter((r[3], r[4]) for r in rows)
    for rule in ('hint', 'choice', 'mistake', 'order'):
        print(f'{rule:8}', sum(v for (r, _), v in count.items() if r == rule), {k: v for (r, k), v in count.items() if r == rule})
    bad = [r for r in rows if r[4] in FAILS and tuple(map(str, r[:4])) not in known]
    if not args.units:
        lines = ['\t'.join(NEW)] + ['\t'.join(map(str, r)) for r in rows if r[4] != 'ok']
        lines += ['\t'.join([n, 'dialogue', '', 'false alarm', 'flagged', f'{s} | {f}']) for n, s, f in false]
        (BASE / 'plan' / 'answers_report.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    for r in bad: print(*r, sep='\t')
    print(len(bad), 'to look at')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
