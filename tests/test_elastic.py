"""python -m pytest tests    mistake reports and usage: the pages, nginx and Elasticsearch agree on the fields"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import elastic

SETUP = json.loads(elastic.SETUP.read_text(encoding='utf-8'))
PARAMS = SETUP['pipeline']['processors'][0]['script']['params']


def test_every_kept_field_has_a_type():
    kept = {'@timestamp', 'event', 'entry', *PARAMS['texts'], *PARAMS['numbers']}
    assert kept == set(SETUP['template']['template']['mappings']['properties'])


def test_events_of_the_script_are_accepted():
    js = (ROOT / 'tools/site_assets/book.js').read_text(encoding='utf-8')
    assert set(re.findall(r"tell\('(\w+)'", js)) | set(re.findall(r"event:'(\w+)'", js)) == set(PARAMS['events'])


def test_nginx_names_the_stream_and_no_real_address():
    conf = (ROOT / 'deploy/nginx.conf').read_text(encoding='utf-8')
    assert f'http://ELASTICSEARCH_HOST:9200/{elastic.STREAM}/_doc;' in conf
    zone = re.search(r'limit_req zone=(\w+)', conf)[1]
    assert f'zone={zone}:' in conf[:conf.index('\nserver {')]      # part 1 above the server block, or nginx does not start
    assert not re.search(r'\d+\.\d+\.\d+\.\d+', conf)


def test_report_as_text():
    s = elastic.describe({'@timestamp': '2027-01-02T10:20:30Z', 'event': 'report', 'page': 'u3', 'lang': 'en', 'section': 'Step 1', 'exercise': '2', 'comment': 'Typo'})
    assert s.splitlines()[:3] == ['## 2027-01-02 10:20 UTC · u3 · en · Step 1 · exercise 2', 'File: source/u03.txt, site version ?', 'Reader: Typo']


def test_reports_as_json():
    hits = [{'_id': 'a1', '_source': {'page': 'cp2', 'comment': 'kąsti'}}]
    for ascii_only in (True, False):
        assert json.loads(elastic.as_json(hits, ascii_only)) == [{'id': 'a1', 'file': 'source/cp2.txt', 'page': 'cp2', 'comment': 'kąsti'}]
    assert elastic.as_json(hits, True).isascii()


def test_source_files_exist():
    for page in ('u2', 'u72', 'cp18'):
        assert list(ROOT.glob('*/' + elastic.source(page)))
    for f in elastic.source('u1').split(' and '):
        assert (ROOT / f).exists()
