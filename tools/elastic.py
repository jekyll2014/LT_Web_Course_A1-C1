"""Mistake reports and usage of the book site, kept in Elasticsearch.

python -X utf8 tools/elastic.py setup            once: makes the stream keep only the known fields (deploy/elastic.json)
python -X utf8 tools/elastic.py reports [days]   the mistake reports as text, newest first (default: 30 days)
python -X utf8 tools/elastic.py reports [days] --json [file]   the same as JSON, on the screen or in the file (UTF-8)
python -X utf8 tools/elastic.py usage [days]     opened pages and checked exercises (default: 30 days)
The address comes from the environment variable ELASTICSEARCH_URI. The pages send through nginx (deploy/nginx.conf, /api/log).
"""
import argparse, json, os, sys, urllib.error, urllib.request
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
    if page == 'u1':         # the only unit without a bilingual source
        return 'A1/ru/u01.md and A1/en/u01.md'
    if page[:1] == 'u' and page[1:].isdigit():
        return f'source/u{int(page[1:]):02d}.txt'
    return f'source/{page}.txt' if page[:2] == 'cp' else 'tools/site_tables.py'


def describe(x):
    """One report as text."""
    where = ' · '.join(filter(None, [x.get('page'), x.get('lang'), x.get('section'), x.get('exercise') and 'exercise ' + x['exercise']]))
    out = [f"## {x['@timestamp'][:16].replace('T', ' ')} UTC · {where}", f"File: {source(x.get('page', ''))}, site version {x.get('version', '?')}", f"Reader: {x['comment']}"]
    out += [f'{name}: {x[k]}' for k, name in (('picked', 'Selected text'), ('answer', "Reader's answers"), ('text', 'Text as shown')) if x.get(k)]
    return '\n'.join(out)


def as_json(hits, ascii_only):
    """The reports as a JSON list; "id" and "file" (the source to correct) are added to the fields of the report."""
    return json.dumps([{'id': h['_id'], 'file': source(h['_source'].get('page', '')), **h['_source']} for h in hits], ensure_ascii=ascii_only, indent=2)


def reports(days, to=None):
    """to: None = text, '' = JSON on the screen, else the name of a JSON file"""
    r = call('POST', f'{STREAM}/_search?ignore_unavailable=true', {'size': 500, 'sort': [{'@timestamp': 'desc'}], 'track_total_hits': True,
             'query': {'bool': {'filter': [{'term': {'event': 'report'}}, since(days)]}}})['hits']
    if to is not None:
        if r['total']['value'] > len(r['hits']):
            print(f"only the newest {len(r['hits'])} of {r['total']['value']} reports", file=sys.stderr)
        if to:
            Path(to).write_text(as_json(r['hits'], False) + '\n', encoding='utf-8')
            print(f"{len(r['hits'])} reports written to {to}")
        else:                # in a pipe, letters as \uXXXX: PowerShell would break them otherwise
            print(as_json(r['hits'], not sys.stdout.isatty()))
        return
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
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('what', choices=['setup', 'reports', 'usage'])
    p.add_argument('days', nargs='?', type=int, default=30)
    p.add_argument('--json', nargs='?', const='', metavar='file', help='only for reports')
    a = p.parse_args()
    if a.json is not None and a.what != 'reports':
        p.error('--json works only with reports')
    if a.what == 'setup':
        setup()
    elif a.what == 'reports':
        reports(a.days, a.json)
    else:
        usage(a.days)
