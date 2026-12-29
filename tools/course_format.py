"""The source format of a unit or checkpoint (<level>/source/*.txt): its check and its parser, for all programs that read it.

  python tools/course_format.py [u05 cp2 ...]     lists the problems of the sources (all when none is named)

validate(text, name) -> [(line, problem)]; a problem that starts with "warning: " does not stop build.py.
parse(text) -> title, intro, words, special words, steps, checkpoint parts, notes, answers (raw bilingual bodies)."""
import collections, re, sys

PAIR = re.compile(r'\{([^{}|]*(?:\|(?!\|)[^{}|]*)*)\|\|([^{}]*)\}')
MARKS = ('@ru', '@en', '@end')
WARN = 'warning: '


def side(text, i):
    """One edition (0 ru, 1 en) of a bilingual text; __x__ headings become bold."""
    out, mode = [], None
    for line in text.split('\n'):
        if line in MARKS:
            mode = None if line == '@end' else line[1:]
        elif mode is None or mode == ('ru', 'en')[i]:
            out.append(line)
    text = PAIR.sub(lambda m: m.group(i + 1), '\n'.join(out))
    text = re.sub(r'(?m)^__(.+?)__', r'**\1**', text)
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def both(text):
    return {'ru': side(text, 0), 'en': side(text, 1)}


def sections(text):
    """[(heading line, body)] of the ## sections."""
    parts = re.split(r'(?m)^## (.*)$', text)
    return parts[0], [(parts[i], parts[i + 1]) for i in range(1, len(parts), 2)]


def numbered(cell):
    """'1 **a** · 2 **b**' or '1) x · 2) y' -> {1: '**a**', 2: '**b**'}"""
    found, last = {}, None
    for part in re.split(r' · ', side(cell, 1)):
        m = re.match(r'^(\d+)\)? +(.*)$', part.strip())
        if m:
            last = int(m[1])
            found[last] = m[2].strip()
        elif last is not None:
            found[last] += ' · ' + part.strip()
    return found


def answer_table(body):
    """{'6': cell, ..., 'test': cell} of the answers section (raw cells)."""
    rows = {}
    for line in body.split('\n'):
        m = re.match(r'^\| (.+?) \| (.*) \|$', line)
        if m:
            key = side(m[1], 1).strip()
            rows['test' if key == 'Test' else key] = m[2]
    return rows


def words(body):
    """[(group title {ru,en}, [{'heads', 'ru', 'en', 'special', 'parts'}])]"""
    groups = []
    for line in body[body.index('WORDS\n') + 6:body.index('\nENDWORDS')].split('\n'):
        if line.startswith('G '):
            title = re.sub(r' \(\d+\)$', '', line[2:])
            groups.append((both(title), []))
        elif line.strip():
            cell = (line + '|||').split('|')
            head, ru, en = cell[0].strip(), cell[1].strip(), cell[2].strip()
            mark = re.search(r' ?\(E\d[^)]*\)', head)
            head = re.sub(r' ?\([^)]*\)', '', head).strip()
            heads = [h.strip() for h in re.split('[,:]', head)]          # 'būti: esu, esi, yra …'
            bare = [re.sub('[\u0300\u0301\u0303]', '', h) for h in heads]
            is_verb = len(heads) > 1 and re.search(r'(ti|tis)$', bare[0]) and not bare[1].endswith('ė')
            is_verb = is_verb or ':' in head
            groups[-1][1].append({'head': head, 'heads': heads, 'ru': side(ru, 0), 'en': side(en, 1),
                                  'special': bool(mark), 'verb': bool(is_verb)})
    return groups


def exercises(body):
    """({number: (title raw, [numbered item lines], block)}, body without the exercises)"""
    found, rest, current = {}, [], None
    for line in body.split('\n'):
        m = re.match(r'^EX (\d+) \d (.*)$', line)
        if m:
            current = found[int(m[1])] = [m[2], [], []]
        elif current is None or re.match(r'^(#|__)', line):
            current = None
            rest.append(line)
        elif side(line, 0).startswith('**Итог шага'):
            current = None
        else:
            item = re.match(r'^(\d+)\. (.*)$', line)
            current[1].append((int(item[1]), item[2])) if item else current[2].append(line)
    rest = '\n'.join(l for l in rest if not side(l, 0).startswith('**Итог шага'))
    return found, re.sub(r'\n{3,}', '\n\n', rest).strip()


def parse(text):
    head, parts = sections(text)
    unit = {'title': both(re.search(r'(?m)^# (.*)$', head)[1]),
            'intro': both(re.sub(r'(?m)^# .*$', '', head)), 'words': [], 'special': '', 'steps': {}, 'notes': '',
            'parts': {}}
    for title, body in parts:
        ru = side(title, 0)
        step = re.match(r'Шаг (\d)', ru)
        part = re.match(r'Часть (\w)', ru)
        if 'WORDS\n' in body:
            unit['words'] = words(body)
            m = re.search(r'(?ms)^### \{Слова-исключения[^\n]*\n(.*)', body)
            unit['special'] = m[1].strip() if m else ''
        elif step:
            unit['steps'][int(step[1])] = body
        elif part:
            unit['parts'][part[1]] = body
        elif ru.startswith('На что обратить'):
            unit['notes'] = body.strip()
        elif ru == 'Ответы':
            unit['answers'] = answer_table(body)
    return unit


def validate(text, name):
    """[(line number, problem)] of one source."""
    found, lines = [], text.split('\n')
    add = lambda n, problem: found.append((n, problem))
    block = where = group = heading = None
    exs, transcript, answers, tests, heads = {}, set(), {}, {}, {}
    total = 0

    def close_group():
        if group and group[1] != group[2]:
            add(group[0], f'the group says {group[1]} words, it has {group[2]}')

    for n, l in enumerate(lines, 1):
        if l.lstrip().startswith('@'):
            if l not in MARKS:
                add(n, f'marker line "{l}": only @ru, @en and @end, alone on the line')
            elif l == '@end':
                if block is None: add(n, '@end without @ru or @en')
                block = None
            else:   # @en directly after @ru closes it
                if block == l: add(n, f'{l} inside {l}')
                block = l
            continue
        rest = PAIR.sub('', l)
        if re.search(r'[{}]|\|\|', re.sub(r'^\|.*\|$', lambda m: m[0].replace('| |', ''), rest)):
            add(n, 'braces: every {…} needs its } on the same line and exactly one ||')
        elif any('||' in m[2] for m in PAIR.finditer(l)):
            add(n, 'braces: more than one || in a pair')
        if l.strip() in ('WORDS', 'ENDWORDS'):
            if l != l.strip(): add(n, f'{l.strip()} must be alone on the line')
            if (l.strip() == 'WORDS') == (where == 'words'): add(n, f'{l.strip()} without its partner')
            close_group(); group = None
            where = 'words' if l.strip() == 'WORDS' else None
            continue
        if where == 'words':
            if l.startswith('G '):
                close_group()
                m = re.search(r' \((\d+)\)$', l)
                if not m: add(n, 'the group line has no number of words at its end')
                group = [n, int(m[1]) if m else None, 0]
                if not m: group = None
            elif l.strip():
                total += 1
                if group: group[2] += 1
                if l.count('|') != 3: add(n, f'a word line has 4 fields, this one {l.count("|") + 1}: {l}')
                head = l.split('|')[0].strip()
                if head in heads: add(n, f'{WARN}"{head}" is also in line {heads[head]}')
                heads.setdefault(head, n)
            continue
        if l.startswith('## '):
            ru = side(l[3:], 0)
            m = re.match(r'(\d+) нов', ru)
            if m: heading = (n, int(m[1]))
            where = 'test' if re.match(r'Шаг 6', ru) else 'transcripts' if ru.startswith('Тексты для чтения вслух') else 'answers' if ru == 'Ответы' else None
        if l.startswith('EX'):
            m = re.match(r'EX (\d+) ([1-5]) (\S.*)$', l)
            if not m:
                add(n, 'an exercise line is "EX <number> <rung 1-5> <title>"')
            else:
                if int(m[1]) != len(exs) + 1: add(n, f'exercise {m[1]} comes after {len(exs)}')
                exs[int(m[1])] = (n, int(m[2]), side(m[3], 1))
        row = re.match(r'^\| (.+?) \| (.*) \|$', l)
        if row and where == 'test' and row[1].isdigit():
            if int(row[1]) != len(tests) + 1: add(n, f'test item {row[1]} comes after {len(tests)}')
            tests[int(row[1])] = (n, side(row[2], 1))
        elif row and where == 'transcripts':
            transcript.add(side(row[1], 1))
        elif row and where == 'answers':
            answers['Test' if side(row[1], 1) == 'Test' else side(row[1], 1)] = (n, row[2])
        if re.search(r'^(?:\d+\. |- )?\*\*Ar [^*?]*\.\*\*$', l) and '→' not in l:
            add(n, f'{WARN}a question with Ar ends with a full stop')
    if block: add(len(lines), f'{block} is not closed by @end')
    if where == 'words': add(len(lines), 'WORDS without ENDWORDS')
    if heading and heading[1] != total: add(heading[0], f'the heading says {heading[1]} new words, the list has {total}')
    if name[0] != 'u': return found
    if not exs: add(1, 'no exercises')
    for k, (n, rung, title) in exs.items():
        dictation = 'dictation' in title.lower()
        if rung != 5 and not dictation and str(k) not in answers: add(n, f'exercise {k} has no row in the answers')
        if (dictation or title.startswith('Listen')) and str(k) not in transcript: add(n, f'exercise {k} has no text to read aloud')
    for k in answers:
        if k.isdigit() and int(k) not in exs: add(answers[k][0], f'answers for exercise {k}, which is not there')
    if len(tests) != 20: add(1, f'the test has {len(tests)} items, not 20')
    if 'Test' not in answers:
        add(1, 'no answers for the test')
    elif sorted(numbered(answers['Test'][1])) != list(range(1, 21)):
        add(answers['Test'][0], f'the answers of the test are not 1 to 20: {sorted(set(range(1, 21)) ^ set(numbered(answers["Test"][1])))}')
    for k, (n, task) in tests.items():
        if task.startswith('Listen') and f'Test {k}' not in transcript: add(n, f'test item {k} has no text to read aloud')
    return found + step_results(lines)


def step_results(lines):
    """Warnings: "Step result: 80% (8 of 10)" with another number of items in the step."""
    found, step, items = [], 0, {}
    current = None
    for n, l in enumerate(lines, 1):
        if l.startswith('## '): step, items, current = n, {}, None
        m = re.match(r'EX (\d+) \d (.*)$', l)
        if m:
            current = m[1]; items[current] = 0
        elif current and re.match(r'\d+\. ', l):
            items[current] += 1
        m = re.search(r'\*\*Step result:\*\* \d+% \(\d+ of (\d+)\)', side(l, 1))
        if m and items and all(items.values()) and sum(items.values()) != int(m[1]):
            found.append((n, f'{WARN}the step result counts {m[1]} items, the step has {sum(items.values())}'))
    return found


if __name__ == '__main__':
    from build import BASE, root
    sys.stdout.reconfigure(encoding='utf-8')
    count = collections.Counter()
    for u in sys.argv[1:] or sorted(p.stem for p in BASE.glob('*/source/*.txt')):
        for n, problem in validate((root(u) / 'source' / f'{u}.txt').read_text(encoding='utf-8'), u):
            print(f'{u}:{n}: {problem}')
            count[problem.startswith(WARN)] += 1
    print(f'{count[False]} errors, {count[True]} warnings')
    sys.exit(count[False] > 0)
