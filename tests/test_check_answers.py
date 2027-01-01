"""python -m pytest tests/test_check_answers.py    the shapes of items that check_answers.py reads (no dictionary needed)"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import check_answers as c
from build import BASE


class Tables:
    known = {'pirkti': {'pirkti', 'perku', 'perka'}, 'lėkštė': {'lėkštė', 'lėkščių'}}
    def forms(self, given): return self.known.get(given, set())
    def is_form(self, answer, given): return answer in self.forms(given) or answer.startswith('ne') and answer[2:] in self.forms(given)


def verdict(item, answer, title='', check=lambda s: ''):
    source = (BASE / 'A1/source/u09.txt').read_text(encoding='utf-8')
    head, rest = source.split('EX 9 3 ', 1)
    text = head + f'EX 9 3 {title or "x"}\n\n1. {item}\n\n## ' + rest.split('\n## ', 1)[1]
    text = '\n'.join(f'| 9 | 1 {answer} |' if l.startswith('| 9 | 1 **') else l for l in text.split('\n'))
    return [r[3:5] for r in c.check_unit('u09', text, Tables(), check) if r[1] == '9']


def test_hint():
    assert verdict('**Jie … grybų.** (pirkti)', '**perka**') == [('hint', 'ok')]
    assert verdict('**Jie … grybų.** (pirkti)', '**Jie neperka grybų.**') == [('hint', 'ok')]
    assert verdict('**Jie … grybų.** (pirkti)', '**pirko**') == [('hint', 'not a form of the hint')]
    assert verdict('**daug** + lėkštė → …', '**daug lėkščių**') == [('hint', 'ok')]
    assert verdict('**Jie … grybų.** (vogti)', '**vagia**') == [('hint', 'hint not in the dictionary')]


def test_choice():
    sees = lambda s: 'penki' if 'penki ' in s else ''
    assert verdict('**Perku penki / penkis bananus.**', '**penkis**', check=sees) == [('choice', 'ok')]
    assert verdict('**Perku penki / penkis bananus.**', '**penki**', check=sees) == [('choice', 'answer flagged')]
    assert verdict('**Perku penki / penkis bananus.**', '**penkių**') == [('choice', 'not an option')]
    assert c.options_of('**Bankas yra į dešinę / dešinėje.**')[1] == ('dešinėje', ['Bankas yra į dešinėje.', 'Bankas yra dešinėje.'])


def test_order_and_mistake():
    assert verdict('**daug / turguje / žmonių / yra**', '**Turguje yra daug žmonių.**') == [('order', 'ok')]
    assert verdict('**daug / turguje / žmonių / yra**', '**Turguje buvo daug žmonių.**', 'Put the words in order') == [('order', 'other words')]
    title = '{Найдите и исправьте ошибку||Find and correct the mistake}'
    assert verdict('Ieškau knygyną.', '**Ieškau knygyno.**', title, lambda s: 'x' if 'knygyną' in s else '') == [('mistake', 'ok')]
    assert verdict('Ieškau knygyno.', '**Ieškau knygyną.**', title, lambda s: 'x' if 'knygyną' in s else '') == [('mistake', 'answer flagged')]
