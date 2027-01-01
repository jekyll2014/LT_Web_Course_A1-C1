"""python -m pytest tests    the numbers in the README are the numbers of the files"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import stats


def test_readme_is_up_to_date():
    readme = (stats.ROOT / 'README.md').read_text(encoding='utf-8')
    assert stats.table(stats.count()) in readme, 'run tools/stats.py'
