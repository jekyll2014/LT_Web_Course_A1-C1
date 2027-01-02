"""Mistake reports and usage of the book site, kept in Elasticsearch.

python -X utf8 tools/elastic.py setup            once: makes the stream keep only the known fields (deploy/elastic.json)
python -X utf8 tools/elastic.py reports [days]   the mistake reports as text, newest first (default: 30 days)
python -X utf8 tools/elastic.py usage [days]     opened pages and checked exercises (default: 30 days)
The address comes from the environment variable ELASTICSEARCH_URI. The pages send through nginx (deploy/nginx.conf, /api/log).
"""
import json, os, sys, urllib.error, urllib.request
from pathlib import Path

STREAM = 'logs-ltcourse-default'
SETUP = Path(__file__).resolve().parent.parent / 'deploy' / 'elastic.json'


def call(method, path, body=None):
    base = os.environ.get('ELASTICSEARCH_URI')
    if not base:
        sys.exit('Set ELASTICSEARCH_URI first, for example http://host:9200')
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(base.rstrip('/') + '/' + path, data, {'Content-Type': 'application/json'}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=20) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        sys.exit(f'{method} {path}: {e.code} {e.read().decode(errors="replace")[:600]}')
    except OSError as e:
        sys.exit(f'Elasticsearch does not answer: {e}')


def setup():
    d = json.loads(SETUP.read_text(encoding='utf-8'))
    call('PUT', '_ingest/pipeline/ltcourse', d['pipeline'])
    call('PUT', '_index_template/logs-ltcourse', d['template'])
    print(f'Ready: pipeline ltcourse, template logs-ltcourse, stream {STREAM}')


def since(days):
    return {'range': {'@timestamp': {'gte': f'now-{days}d'}}}


def source(page):
    """The file to correct for a page."""
    if page[:1] == 'u' and page[1:].isdigit():
        return f'source/u{int(page[1:]):02d}.txt'
    return f'source/{page}.txt' if page[:2] == 'cp' else 'tools/site_tables.py'


def describe(x):
    """One report as text."""
    where = ' · '.join(filter(None, [x.get('page'), x.get('lang'), x.get('section'), x.get('exercise') and 'exercise ' + x['exercise']]))
    out = [f"## {x['@timestamp'][:16].replace('T', ' ')} UTC · {where}", f"File: {source(x.get('page', ''))}, site version {x.get('version', '?')}", f"Reader: {x['comment']}"]
    out += [f'{name}: {x[k]}' for k, name in (('picked', 'Selected text'), ('answer', "Reader's answers"), ('text', 'Text as shown')) if x.get(k)]
    return '\n'.join(out)


def reports(days):
    r = call('POST', f'{STREAM}/_search?ignore_unavailable=true', {'size': 500, 'sort': [{'@timestamp': 'desc'}], 'track_total_hits': True,
             'query': {'bool': {'filter': [{'term': {'event': 'report'}}, since(days)]}}})['hits']
    print(f"{r['total']['value']} reports in {days} days" + (', the newest 500 below' if r['total']['value'] > 500 else ''))
    for h in r['hits']:
        print('\n' + describe(h['_source']))


def usage(days):
    def count(**f):
        return {'filter': {'bool': {'filter': [{'term': {k: v}} for k, v in f.items()]}}}
    a = call('POST', f'{STREAM}/_search?ignore_unavailable=true', {'size': 0, 'query': since(days), 'aggs': {
        'views': {**count(event='view'), 'aggs': {'page': {'terms': {'field': 'page', 'size': 15}}, 'lang': {'terms': {'field': 'lang'}}, 'screen': {'terms': {'field': 'screen'}}, 'from': {'terms': {'field': 'from'}}}},
        'visits': count(event='view', entry=True), 'finish': count(event='finish'), 'answers': count(event='answers'), 'report': count(event='report'),
        'check': {**count(event='check'), 'aggs': {'right': {'sum': {'field': 'right'}}, 'filled': {'sum': {'field': 'filled'}},
                  'ex': {'multi_terms': {'terms': [{'field': 'page'}, {'field': 'exercise'}], 'size': 500}, 'aggs': {'right': {'sum': {'field': 'right'}}, 'filled': {'sum': {'field': 'filled'}}}}}}}}).get('aggregations')
    if not a:
        print('Nothing recorded yet')
        return
    row = lambda b: ', '.join(f"{x['key']} {x['doc_count']}" for x in b['buckets'] if x['key'] != '') or '-'
    v, c = a['views'], a['check']
    print(f"{days} days: {v['doc_count']} pages opened in {a['visits']['doc_count']} visits, {c['doc_count']} exercises checked ({c['right']['value']:.0f} of {c['filled']['value']:.0f} gaps right), "
          f"answers opened {a['answers']['doc_count']}, units finished {a['finish']['doc_count']}, mistake reports {a['report']['doc_count']}")
    print(f"Pages: {row(v['page'])}\nLanguage: {row(v['lang'])}\nScreen: {row(v['screen'])}\nCame from: {row(v['from'])}")
    hard = sorted((b['right']['value'] / b['filled']['value'], b['key'], b['doc_count']) for b in c['ex']['buckets'] if b['filled']['value'] >= 10)[:10]
    print('Hardest exercises (10 answers or more): ' + (', '.join(f'{p} exercise {n} {share:.0%}' for share, (p, n), _ in hard) or '-'))


if __name__ == '__main__':
    what, days = (sys.argv[1:] + [''])[0], int(sys.argv[2]) if len(sys.argv) > 2 else 30
    if what == 'setup':
        setup()
    elif what == 'reports':
        reports(days)
    elif what == 'usage':
        usage(days)
    else:
        sys.exit(__doc__)
