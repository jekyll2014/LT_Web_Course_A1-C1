"""python -X utf8 tools/stats.py    counts the book and writes the numbers into README.md (between the two "numbers" marks)"""
import collections
import pathlib
import re
import course_format as c

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARK = re.compile(r'(<!-- numbers -->\n).*?(<!-- /numbers -->)', re.S)


def count(root=ROOT):
    n = collections.Counter()
    for p in root.glob('[ABC][12]/source/*.txt'):
        text = p.read_text(encoding='utf-8')
        unit = c.parse(text)
        n['units' if p.name[0] == 'u' else 'checkpoints'] += 1
        words = sum(len(g[1]) for g in unit['words'])
        n['words'] += words
        n['units with a word list'] += bool(words)
        blocks = [c.exercises(body)[0] for body in unit['steps'].values()]
        n['exercises'] += sum(map(len, blocks))
        n['numbered lines'] += sum(len(items) for b in blocks for _, items, _ in b.values())
        for step, body in unit['steps'].items():
            n['test questions'] += len(re.findall(r'(?m)^\| \d+ \|', body)) if step == 6 else 0
    for p in root.glob('site/en/*.html'):
        if p.name.startswith(('unit', 'checkpoint')):
            page = p.read_text(encoding='utf-8')
            n['audio texts'] += page.count('class="audio"')
            n['input fields'] += page.count('class="gap"')
    return n


def table(n):
    rows = [('Units with a bilingual source', f"{n['units']} (and unit 1)"), ('Checkpoints', n['checkpoints']),
            ('New words, units 2 to 72', f"{n['words']:,} (and 40 in unit 1)"), ('Exercises, units 2 to 72', f"{n['exercises']:,}"),
            ('Numbered lines in them', f"{n['numbered lines']:,}"), ('Test questions', f"{n['test questions']:,}"),
            ('Audio texts on the site (one edition)', n['audio texts']), ('Input fields on the site (one edition)', f"{n['input fields']:,}")]
    return '| Numbers | |\n|---|---|\n' + ''.join(f'| {a} | {b} |\n' for a, b in rows)


if __name__ == '__main__':
    out = table(count())
    readme = ROOT / 'README.md'
    text = readme.read_bytes().decode('utf-8')
    new, k = MARK.subn(lambda m: m[1] + out + m[2], text.replace('\r\n', '\n'))
    assert k == 1, 'README.md has no "numbers" marks'
    readme.write_bytes(new.replace('\n', '\r\n').encode('utf-8') if '\r\n' in text else new.encode('utf-8'))
    print(out)
