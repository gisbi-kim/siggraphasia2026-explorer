"""Build the SIGGRAPH Asia 2026 Technical Papers index from public metadata."""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import threading
import time
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

PROGRAM = 'https://sa2026.conference-schedule.org/'
REFERENCE = 'https://jiongchen.github.io/siggraph-asia-2026-technical-papers/'
LOCAL = dt.timezone(dt.timedelta(hours=8))
WORKER = threading.local()


def clean(s):
    return ' '.join(unicodedata.normalize('NFC', s).split())


def text(tag):
    return clean(tag.get_text(' ', strip=True))


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC', s).casefold() if c.isalnum())


def page(url):
    if not hasattr(WORKER, 'client'):
        WORKER.client = requests.Session()
    for attempt in range(5):
        try:
            r = WORKER.client.get(url, timeout=(12, 50))
            r.raise_for_status()
            return BeautifulSoup(r.content.decode('utf8'), 'lxml')
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 1))


def presentation(url):
    detail = page(url)
    header = detail.select_one('.info-section.presentation-title')
    if header is None:
        raise ValueError(f'Missing presentation title at {url}')
    byline = detail.select('.presenter-details-sect .author .presenter-name')
    orgs = detail.select('.presenter-details-sect .author .presenter-institution')
    return dict(title=text(header), authors=[text(t) for t in byline],
                affiliations=list(dict.fromkeys(text(t) for t in orgs if text(t))))


def with_details(rows, cache):
    if cache:
        cache.mkdir(exist_ok=True, parents=True)
    def one(row):
        dest = cache / (row['id'] + '.json') if cache else None
        if dest and dest.exists():
            return json.loads(dest.read_text(encoding='utf8'))
        data = presentation(row['url'])
        if dest:
            dest.write_text(json.dumps(data, ensure_ascii=False), encoding='utf8')
        return data
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one, rows))


def references(source):
    by_title = {}
    for a in source.select('a.conference-paper-title'):
        if text(a.find_previous('h2')) == 'Award announcement supplement':
            continue
        link = a['href']
        match = re.fullmatch(r'https://dl\.acm\.org/doi/(10\.1145/\d+(?:\.\d+)?)', link)
        if not match:
            raise ValueError(f'Unexpected reference URL {link}')
        doi = match[1]
        key = norm(a.find(string=True))
        if key in by_title:
            raise ValueError(f'Ambiguous reference title {key}')
        badge = a.select_one('.conference-award-badge')
        by_title[key] = {
            'doi': doi,
            'award': text(badge) if badge else None,
            'session': text(a.find_previous('h3')),
        }
    return by_title


def publication(doi):
    # The collected DOI metadata was checked against OpenAlex and Crossref.
    if doi.startswith('10.1145/3829340.'):
        return 'SIGGRAPH Asia proceedings'
    if doi.startswith('10.1145/3799902.'):
        return 'SIGGRAPH proceedings'
    if re.fullmatch(r'10\.1145/\d+', doi):
        return 'ACM Transactions on Graphics'
    raise ValueError(f'Unrecognized publication {doi}')


def local_time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(LOCAL)


def scheduled(day, source, by_title):
    sessions = {r['psid']: r for r in source.select('tr[ssid="none"][etypes="sstype101"]')}
    for entry in source.select('tr[ssid]'):
        pid = entry['ssid']
        if not pid.startswith(('papers_', 'papersdef_', 'tog_')):
            continue
        # Four award entries point to the Best Paper session from both of
        # their scheduled slots. Use the containing topical session for time.
        parent = entry.find_parent('tr')
        code = next(c for c in parent['class'] if c in sessions)
        session = sessions[code]
        label = text(session.select_one('.presentation-title'))
        if label == 'Technical Papers Best Paper Session':
            continue
        a = entry.select_one('.title-speakers-td > a')
        title = text(a)
        info = by_title[norm(title)]
        if norm(label) != norm(info['session']):
            raise ValueError(f'Session mismatch at {pid}: {label} / {info["session"]}')
        start = local_time(entry['s_utc'])
        end = local_time(entry['e_utc'])
        if start.date().isoformat() != day or end <= start:
            raise ValueError(f'Unexpected schedule for {pid}')
        row = dict(id=pid, title=title,
                   authors=[text(t) for t in entry.select('.author .presenter-name')],
                   session=label, code=code, date=day, time=f'{start:%H:%M}–{end:%H:%M}',
                   room=text(session.select_one('.presentation-location')),
                   type=publication(info['doi']), doi=info['doi'],
                   url=urljoin(PROGRAM, a['href']))
        if info['award']:
            row['award'] = info['award']
        tags = [text(t) for t in session.select('.keywords .program-track') if text(t)]
        if tags:
            row['keywords'] = list(dict.fromkeys(tags))
        yield row


def schedule():
    by_title = references(page(REFERENCE))
    root = page(PROGRAM)
    rows = []
    for node in root.select('.tablesched[source]'):
        day = node['date']
        if '2026-12-01' <= day <= '2026-12-04':
            source = page(urljoin(PROGRAM, node['source']))
            rows.extend(scheduled(day, source, by_title))
    if set(by_title) != {norm(r['title']) for r in rows}:
        raise ValueError('Official schedule and DOI directory differ')
    return rows


def merge(rows, details):
    for row, detail in zip(rows, details, strict=True):
        if row['title'] != detail['title'] or row['authors'] != detail['authors']:
            raise ValueError(f'Check detail fields for {row["id"]}')
        orgs = [clean(t.strip('\u200c\u200b')) for t in detail['affiliations']]
        orgs = list(dict.fromkeys(t for t in orgs if t.casefold() not in ('', 'n/a', '-', '=')))
        if orgs:
            row['affiliations'] = orgs
    return rows


AWARDS = {
    'Best Paper': {'papers_1946', 'papers_2802', 'papers_1947', 'papers_2156'},
    'Honorable Mention': {'papers_1930', 'papers_2331', 'papers_1236', 'papers_1319', 'papers_1713'},
}


def validate(rows):
    if len(rows) != 339:
        raise ValueError('Unexpected technical paper count')
    for key in ('id', 'doi', 'title', 'url'):
        if len({r[key] for r in rows}) != 339:
            raise ValueError(f'Unexpected duplicate {key}')
    if len({r['code'] for r in rows}) != 55 or len({r['session'] for r in rows}) != 55:
        raise ValueError('Check session count')
    if Counter(r['date'] for r in rows) != {
        '2026-12-01': 73, '2026-12-02': 74, '2026-12-03': 124, '2026-12-04': 68
    }:
        raise ValueError('Check local dates')
    if Counter(r['type'] for r in rows) != {
        'SIGGRAPH Asia proceedings': 220, 'ACM Transactions on Graphics': 107,
        'SIGGRAPH proceedings': 12
    }:
        raise ValueError('Check publication counts')
    if {r.get('award') for r in rows if r.get('award')} != set(AWARDS):
        raise ValueError('Check award categories')
    for name, ids in AWARDS.items():
        if {r['id'] for r in rows if r.get('award') == name} != ids:
            raise ValueError(f'Check awards for {name}')
    required = {'id', 'title', 'authors', 'date', 'time', 'room', 'session', 'code',
                'type', 'keywords', 'doi', 'url'}
    for r in rows:
        if set(r) - {'award', 'affiliations'} != required or not all(r.values()):
            raise ValueError(f'Unexpected or empty metadata field at {r["id"]}')
        parsed = urlsplit(r['url'])
        q = parse_qs(parsed.query)
        if (parsed.scheme != 'https' or parsed.netloc != urlsplit(PROGRAM).netloc
                or set(q) != {'post_type', 'p', 'id', 'sess'} or q['id'] != [r['id']]
                or q['p'] != ['15'] or q['post_type'] != ['page']):
            raise ValueError(f'Unexpected presentation URL for {r["id"]}')
        if q['sess'] != [r['code']] and (q['sess'] != ['sess157'] or r.get('award') != 'Best Paper'):
            raise ValueError(f'Check topical session for {r["id"]}')
        if publication(r['doi']) != r['type'] or not re.fullmatch(r'\d\d:\d\d–\d\d:\d\d', r['time']):
            raise ValueError(f'Unexpected DOI or time for {r["id"]}')
        if re.search(r'@|https?://|\.pdf\b|\ufffd|<[^>]+>', str({k: v for k,v in r.items() if k != 'url'}), re.I):
            raise ValueError(f'Check public field on {r["id"]}')
    print(len(rows), 'papers,', len({r['code'] for r in rows}), 'topical sessions,',
          sum(bool(r.get('affiliations')) for r in rows), 'with affiliations')
    print(dict(Counter(r['type'] for r in rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, help='Optional paper metadata cache outside the site')
    parser.add_argument('--check', action='store_true', help='Validate the saved output offline')
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('data.json'))
    opts = parser.parse_args()
    if opts.cache and opts.cache.resolve().is_relative_to(Path(__file__).resolve().parent):
        parser.error('Specify a cache outside the site folder')
    if opts.check:
        rows = json.loads(opts.output.read_text(encoding='utf8'))
    else:
        rows = schedule()
        merge(rows, with_details(rows, opts.cache))
    validate(rows)
    if not opts.check:
        opts.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
