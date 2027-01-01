"""python -m pytest tests    the committed editions are what build.py makes of the sources"""
import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
from build import ed, root


@pytest.mark.parametrize('edition', ['ru', 'en'])
@pytest.mark.parametrize('unit', ['u09', 'u44', 'cp2'])
def test_edition_is_up_to_date(unit, edition):
    source = (root(unit) / 'source' / f'{unit}.txt').read_text(encoding='utf-8')
    assert ed(source, edition) == (root(unit) / edition / f'{unit}.md').read_text(encoding='utf-8')


def test_pairs_blocks_words_and_exercises():
    source = '# {Урок||Unit}\n@ru\nтолько\n@end\n@en\nonly\n@end\nWORDS\nG {Еда||Food} (1)\ndúona|хлеб|bread|\nENDWORDS\nEX 1 2 {Слова||Words}\n'
    assert ed(source, 'ru') == '# Урок\nтолько\n\n**Еда (1)**\n\n| LT | RU |\n|---|---|\n| **dúona** | хлеб |\n\n**Упражнение 1** (ступень 2). Слова.\n'
    assert ed(source, 'en') == '# Unit\nonly\n\n**Food (1)**\n\n| LT | EN |\n|---|---|\n| **dúona** | bread |\n\n**Exercise 1** (rung 2). Words.\n'
