"""python -m pytest tests    the small rules of the site layout"""
import pathlib, sys
from bs4 import BeautifulSoup
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import site_layout as s

WORDS = {'laba', 'diena', 'kiek', 'kainuoja'}


def soup(html): return BeautifulSoup(html, 'html.parser')


def test_variants():
    assert s.variants('laišku (laiškais)') == 'laišku|laiškais|laišku (laiškais)'
    assert s.variants('ruginė (rugių) duona') == 'ruginė duona|rugių duona|ruginė (rugių) duona'
    assert s.variants('laišku') == 'laišku'


def test_fold_and_plain():
    assert s.fold('Gėlė̃ Žą̃sis') == 'gele zasis'
    assert s.plain('gėlė̃ žą̃sis') == 'gėlė žąsis'


def test_is_lt():
    assert s.is_lt('Laba diena!', WORDS)
    assert not s.is_lt('Good day!', WORDS)
    assert not s.is_lt('Laba diena – добрый день', WORDS) and not s.is_lt('E1', WORDS)


def test_gaps():
    page = soup('<ol><li><b lang="lt">Rašau … draugui.</b></li><li><b lang="lt">Kiek … kainuoja …?</b></li></ol>')
    key = soup('<span>1 <b lang="lt">laišką (laiškus)</b></span><span>2 <b lang="lt">tai</b></span>')
    box = s.gaps(page, page.find_all('ol'), key, '7', {'gap': 'Gap', 'check': 'Check'})
    field, = page.find_all('input')                                  # two gaps in one line: no field
    assert field['data-a'] == 'laišką|laiškus|laišką (laiškus)' and field['data-x'] == '7' and field['aria-label'] == 'Gap 1'
    assert page.li.get_text() == 'Rašau  draugui.' and box.button.get_text() == 'Check'
    assert s.gaps(page, [], key, '7', {'gap': 'Gap', 'check': 'Check'}) is None


def test_polish():
    known = s.latin('**Aš esu** Marta. – Я Марта. (**iš** Latvijos)')
    page = soup('<section class="ex"><ol><li><b lang="lt">Aš esu</b> Marta.</li><li><b lang="lt">Aš esu</b> or that.</li></ol></section>'
                '<table><thead><tr><th></th><th>I</th></tr></thead><tbody><tr><td>aš</td><td>-u</td></tr><tr><td></td><td>x</td></tr></tbody></table>'
                '<table><thead><tr><th>LT</th></tr></thead><tbody><tr><td>namas</td></tr></tbody></table>')
    text = page.get_text()
    s.polish(page, known)
    assert [x.get_text() for x in page.find_all('span', lang='lt')] == [' Marta.']
    assert [x.get_text() for x in page.find_all('th', scope='row')] == ['aš'] and page.get_text() == text


def test_colours_for_old_browsers():
    css = (pathlib.Path(s.__file__).parent / 'site_assets/book.css').read_text(encoding='utf-8')
    plain, new = css.split('@supports(color:light-dark(#fff,#000)){', 1)
    assert ':light-dark(' not in plain
    for name in __import__('re').findall(r'(--\w+):light-dark', new):
        assert f'{name}:#' in plain, name
