"""python -m pytest tests    a noun or verb form is known only from the unit that teaches it (needs the dictionary)"""
import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
from paths import LOOKUP
if not LOOKUP.exists():
    pytest.skip(f'no dictionary at {LOOKUP}', allow_module_level=True)
import check_words as c


@pytest.mark.parametrize('word,form,unit', [
    ('namas', 'namą', 5), ('knyga', 'knygų', 9), ('namas', 'namus', 8), ('namas', 'namu', 10), ('namas', 'namui', 17),
    ('namas', 'namuose', 18), ('namas', 'namais', 20), ('namas', 'namams', 25),
    ('dirbti, dirba, dirbo', 'dirbau', 11), ('dirbti, dirba, dirbo', 'dirbk', 12), ('dirbti, dirba, dirbo', 'dirbs', 16),
    ('dirbti, dirba, dirbo', 'dirbtų', 23), ('naujas, nauja', 'naujesnis', 13), ('naujas, nauja', 'naują', 15), ('pirmas, pirma', 'pirmame', 18),
])
def test_form_opens_with_its_unit(word, form, unit):
    group = (1, word, word, '')
    assert form not in c.forms(group, unit - 1)
    assert form in c.forms(group, unit)
