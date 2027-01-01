"""python -m pytest tests/test_format.py    every rule of course_format.validate finds its mistake in a real unit"""
import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import course_format as f
from build import BASE, ed

TEXT = (BASE / 'A1/source/u09.txt').read_text(encoding='utf-8')
BREAK = [
    ('@end', '@ end', 'marker line'), ('@en\n', '', None), ('@end\n', '', 'not closed'), ('@ru\n', '', None),
    ('{50 новых слов||50 new words}', '{51 новое слово||51 new words}', 'heading says 51'),
    ('{50 новых слов||50 new words}', '{50 новых слов|50 new words}', 'braces'),
    ('{Магазины||Shops}', '{Магазины||Shops', 'braces'), ('{Магазины||Shops}', '{Магазины||Shops||x}', 'braces'),
    ('||Shops} (5)', '||Shops} (6)', 'group says 6'), ('||Shops} (5)', '||Shops}', 'no number'),
    ('kiòskas|киоск|kiosk|', 'kiòskas|киоск|kiosk', '4 fields'),
    ('kiòskas|киоск|kiosk|', 'kasà|киоск|kiosk|', 'also in line'),
    ('ENDWORDS\n', '', 'WORDS'), ('\nWORDS\n', '\n', 'partner'),
    ('EX 4 1 ', 'EX 5 1 ', 'comes after'), ('EX 4 1 ', 'EX 4 ', 'exercise line'), ('EX 4 1 ', 'EX 4 6 ', 'exercise line'),
    ('| 6 | 1 **žmonių**', '| 60 | 1 **žmonių**', 'exercise 6 has no row'),
    ('| 3 | **Laba diena!', '| 33 | **Laba diena!', 'exercise 3 has no text'), ('| 11 | 1 **Kiek', '| 1 | 1 **Kiek', 'exercise 11 has no text'),
    ('| {Тест||Test} 2 | **Ats', '| {Тест||Test} 3 | **Ats', 'item 2 has no text'),
    ('| 7 | **septyni', '| 8 | **septyni', 'comes after'), (' · 7) **eurai**', '', 'not 1 to 20'),
    ('80% (12 из 15).||**Step result:** 80% (12 of 15)', '80% (12 из 14).||**Step result:** 80% (12 of 14)', None),
    ('90% (14 из 15).||**Step result:** 90% (14 of 15)', '90% (14 из 16).||**Step result:** 90% (14 of 16)', None),
]


def test_all_sources_are_clean():
    for p in BASE.glob('*/source/*.txt'):
        assert [x for x in f.validate(p.read_text(encoding='utf-8'), p.stem) if not x[1].startswith(f.WARN)] == [], p.stem


@pytest.mark.parametrize('old,new,problem', [b for b in BREAK if b[2]])
def test_a_mistake_is_named(old, new, problem):
    assert old in TEXT
    assert any(problem in p for _, p in f.validate(TEXT.replace(old, new, 1), 'u09')), f.validate(TEXT.replace(old, new, 1), 'u09')


def test_the_marker_line_is_named():
    n = TEXT.split('\n').index('@end') + 1
    assert (n, 'marker line "@ end": only @ru, @en and @end, alone on the line') in f.validate(TEXT.replace('@end', '@ end'), 'u09')


def test_parse():
    unit = f.parse(TEXT)
    assert sum(len(g[1]) for g in unit['words']) == 50
    assert sorted(unit['steps']) == [1, 2, 3, 4, 5, 6]
    assert unit['answers']['6'].startswith('1 **žmonių**')
    assert len(f.numbered(unit['answers']['test'])) == 20
    assert sorted(f.exercises(unit['steps'][3])[0]) == [6, 7, 8]
    assert f.side('{а||b}', 1) == 'b' and '{' not in ed(TEXT, 'ru')
