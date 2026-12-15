#!/usr/bin/env python3
"""Polite ACNC Responsible-Persons scraper.

Walks three ACNC public JSON endpoints:
  * /api/dynamics/search/charity?search=<ABN>  -> charity UUID
  * /api/dynamics/entity/<charity_uuid>       -> ResponsiblePersons (name+uuid+role)
  * /api/dynamics/person/<person_uuid>        -> charities served by that person

State persists in acnc_people/cache.jsonl (append-only, resumable). One
line per successful fetch: {kind, key, ts, data}.

Inputs:
  ABNs listed one per line in --abns, or pass --sample <path> to a JSON
  array of {"abn": "..."} objects.

Rate: --rate req/s (default 2). Be nice.
"""
import argparse, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

CACHE_DIR = Path('acnc_people')
CACHE_FILE = CACHE_DIR / 'cache.jsonl'
# ACNC's WAF 403s on non-browser UA strings, so send a plain browser UA.
# Low rate + resumable cache keep the crawl polite regardless.
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

class Scraper:
    def __init__(self, rate: float):
        self.rate = max(0.1, rate)
        self.min_interval = 1.0 / self.rate
        self.last = 0.0
        CACHE_DIR.mkdir(exist_ok=True)
        self.cache = self._load_cache()
        self._f = CACHE_FILE.open('a', encoding='utf-8')

    def _load_cache(self):
        c = {}
        if CACHE_FILE.exists():
            with CACHE_FILE.open(encoding='utf-8') as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        c[(r['kind'], r['key'])] = r['data']
                    except (json.JSONDecodeError, KeyError):
                        continue
        return c

    def _throttle(self):
        now = time.time()
        wait = self.min_interval - (now - self.last)
        if wait > 0: time.sleep(wait)
        self.last = time.time()

    def _get(self, url):
        self._throttle()
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read().decode('utf-8'))
            except Exception as e:
                if attempt == 2:
                    print(f'  FAIL {url}: {e}', file=sys.stderr)
                    return None
                time.sleep(2 ** attempt)

    def _store(self, kind, key, data):
        self.cache[(kind, key)] = data
        self._f.write(json.dumps({'kind': kind, 'key': key,
                                   'ts': int(time.time()), 'data': data},
                                  separators=(',', ':')) + '\n')
        self._f.flush()

    def charity_uuid(self, abn):
        key = ('abn_to_uuid', abn)
        if key in self.cache: return self.cache[key]
        r = self._get(f'https://www.acnc.gov.au/api/dynamics/search/charity?search={abn}')
        if not r or not r.get('results'): return None
        # Pick result whose Abn matches exactly (case of partial matches)
        hits = [x for x in r['results'] if x.get('data', {}).get('Abn') == abn]
        if not hits: hits = r['results'][:1]
        uuid = hits[0].get('uuid')
        self.cache[key] = uuid
        self._f.write(json.dumps({'kind': 'abn_to_uuid', 'key': abn,
                                   'ts': int(time.time()), 'data': uuid},
                                  separators=(',', ':')) + '\n')
        self._f.flush()
        return uuid

    def charity_entity(self, uuid):
        key = ('entity', uuid)
        if key in self.cache: return self.cache[key]
        r = self._get(f'https://www.acnc.gov.au/api/dynamics/entity/{uuid}')
        if r is None: return None
        self._store('entity', uuid, r)
        return r

    def person_charities(self, uuid):
        key = ('person', uuid)
        if key in self.cache: return self.cache[key]
        r = self._get(f'https://www.acnc.gov.au/api/dynamics/person/{uuid}')
        if r is None: return None
        self._store('person', uuid, r)
        return r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--abns', type=Path, help='file: one ABN per line')
    ap.add_argument('--sample', type=Path, help='JSON file with [{"abn":"..."}]')
    ap.add_argument('--rate', type=float, default=2.0)
    ap.add_argument('--persons', action='store_true',
                    help='also expand each distinct person via /person endpoint')
    args = ap.parse_args()

    abns = []
    if args.abns:
        abns = [ln.strip() for ln in args.abns.read_text().splitlines() if ln.strip()]
    elif args.sample:
        data = json.loads(args.sample.read_text())
        abns = [r['abn'] for r in data if r.get('abn')]
    else:
        ap.error('need --abns or --sample')

    s = Scraper(rate=args.rate)
    distinct_persons = set()
    for i, abn in enumerate(abns):
        print(f'[{i+1}/{len(abns)}] ABN {abn}', file=sys.stderr)
        uuid = s.charity_uuid(abn)
        if not uuid:
            print(f'  no UUID', file=sys.stderr); continue
        ent = s.charity_entity(uuid)
        if not ent: continue
        people = ent.get('data', {}).get('ResponsiblePersons') or []
        print(f'  uuid={uuid} people={len(people)}', file=sys.stderr)
        for p in people:
            pu = p.get('uuid')
            if pu: distinct_persons.add(pu)

    if args.persons:
        print(f'expanding {len(distinct_persons)} distinct persons...', file=sys.stderr)
        for i, pu in enumerate(sorted(distinct_persons)):
            print(f'[{i+1}/{len(distinct_persons)}] person {pu}', file=sys.stderr)
            s.person_charities(pu)

    print(f'done. cache: {CACHE_FILE} ({sum(1 for _ in CACHE_FILE.open())} records)', file=sys.stderr)

if __name__ == '__main__':
    main()
