"""python -m pytest tests    check_keys.py reports a key that does not fit its exercise (unit 9 with one mistake put in)"""
import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import check_keys
from build import BASE

TEXT = (BASE / 'A1/en/u09.md').read_text(encoding='utf-8')


def report(text, folder, monkeypatch, capsys):
    (folder / 'A1/en').mkdir(parents=True)
    (folder / 'A1/en/u09.md').write_text(text, encoding='utf-8')
    monkeypatch.setattr(check_keys, 'R', folder)
    check_keys.main()
    return capsys.readouterr().out.splitlines()[:-1]                 # the last line counts the files


def test_the_unit_itself_is_clean(tmp_path, monkeypatch, capsys):
    assert report(TEXT, tmp_path, monkeypatch, capsys) == []


@pytest.mark.parametrize('old,new,line', [
    ('· 5 **penkis** ·', '· 5 **penkių** ·', 'en u09 CHOICE 5 '),
    ('**Turguje yra daug žmonių.**', '**Turguje yra žmonių.**', 'en u09 ORDER 2 '),
    ('· 4 **Ieškau knygyno.**', '· 4 **Ieškau knygyną.**', 'en u09 NO MISTAKE 4 '),
    (' · 6 **grybų** |', ' |', 'en u09 COUNT 6 6 5 '),
    ('| 12 | 1 **Kiek', '| 120 | 1 **Kiek', "en u09 KEY ROWS ['12']"),
])
def test_a_wrong_key_is_reported(old, new, line, tmp_path, monkeypatch, capsys):
    assert TEXT.count(old) == 1
    found = report(TEXT.replace(old, new), tmp_path, monkeypatch, capsys)
    assert found and found[0].startswith(line), found
