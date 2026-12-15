#!/usr/bin/env python3
"""Aggregate acnc_people/cache.jsonl into people.json.

Structure:
  {
    "built_at": "...",
    "charity_count": N,
    "person_count": N,
    "charities": [
      {"abn": "...", "uuid": "...", "name": "...", "size": "...",
       "people": [{"name": "...", "uuid": "...", "role": "..."}, ...]},
      ...
    ],
    "persons": [
      {"uuid": "...", "name": "...",
       "charities": [{"abn": "...", "uuid": "...", "name": "...",
                      "status": "...", "role": "..."}, ...]},
      ...
    ],
    "edges": [[charity_abn, person_uuid], ...]
  }
"""
import json, sys, time
from pathlib import Path
from collections import defaultdict

CACHE = Path('acnc_people/cache.jsonl')
OUT = Path('people.json')

def main():
    if not CACHE.exists():
        sys.exit(f'no cache: {CACHE}')

    abn_to_uuid = {}
    entity = {}         # uuid -> raw entity data
    person_results = {} # person_uuid -> search results list
    with CACHE.open() as f:
        for ln in f:
            r = json.loads(ln)
            kind, key, data = r['kind'], r['key'], r['data']
            if kind == 'abn_to_uuid': abn_to_uuid[key] = data
            elif kind == 'entity': entity[key] = data
            elif kind == 'person': person_results[key] = data

    uuid_to_abn = {v: k for k, v in abn_to_uuid.items() if v}

    # charities
    charities = []
    person_role_map = defaultdict(dict)  # (person_uuid, charity_abn) -> role
    person_names = {}  # person_uuid -> name
    for abn, uuid in sorted(abn_to_uuid.items()):
        if not uuid: continue
        ent = entity.get(uuid)
        if not ent: continue
        data = ent.get('data') or {}
        persons = data.get('ResponsiblePersons') or []
        plist = []
        for p in persons:
            pu = p.get('uuid')
            pn = (p.get('Name') or '').strip()
            role = (p.get('Role') or '').strip()
            if pu:
                plist.append({'name': pn, 'uuid': pu, 'role': role})
                person_role_map[(pu, abn)] = role
                if pn and pu not in person_names:
                    person_names[pu] = pn
        charities.append({
            'abn': abn, 'uuid': uuid,
            'name': (data.get('Name') or '').strip(),
            'size': data.get('CharitySize') or data.get('Size'),
            'people': plist,
        })

    # persons
    persons = []
    for pu, sr in sorted(person_results.items()):
        charity_hits = (sr or {}).get('results') or []
        c_list = []
        for h in charity_hits:
            d = h.get('data') or {}
            c_abn = (d.get('Abn') or '').strip()
            c_list.append({
                'abn': c_abn,
                'uuid': h.get('uuid'),
                'name': (d.get('Name') or '').strip(),
                'status': (d.get('Status') or '').strip(),
                'role': person_role_map.get((pu, c_abn), '') or '',
            })
        persons.append({
            'uuid': pu,
            'name': person_names.get(pu, ''),
            'charities': c_list,
            'count': len(c_list),
        })

    # Sort persons by charity-count desc for easy top-N
    persons.sort(key=lambda p: -p['count'])

    edges = []
    for c in charities:
        for p in c['people']:
            edges.append([c['abn'], p['uuid']])

    out = {
        'built_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'charity_count': len(charities),
        'person_count': len(persons),
        'edge_count': len(edges),
        'charities': charities,
        'persons': persons,
        'edges': edges,
    }
    with OUT.open('w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))
    print(f'wrote {OUT} — {len(charities):,} charities, {len(persons):,} persons, '
          f'{len(edges):,} edges', file=sys.stderr)

if __name__ == '__main__':
    main()
