"""Assign each file to an event from events.yaml. Writes <project>/assigned.csv. Usage: assign_events.py <project>"""
import sys, collections, datetime as D
from . import common
from .common import key

def dd(v): return v if isinstance(v, D.date) else D.date.fromisoformat(str(v))

def excluded(cfg, x):
    for e in cfg.get('exclude') or []:
        if isinstance(e, str) and e == key(x): return True
        if isinstance(e, dict) and x['folder'] == e['folder'] and (not x['when'] or x['when'][:10] < str(e['before'])): return True
    return False

def match(e, x):
    if 'folder' not in e and 'from' not in e: return False      # a collection such as Misc: only moved photos
    if 'folder' in e and x['folder'] != e['folder']: return False
    if 'from' in e:
        if not x['when']: return False
        d = D.date.fromisoformat(x['when'][:10])
        if not dd(e['from']) <= d <= dd(e.get('to', e['from'])): return False
        if 'after_time' in e and x['when'][11:16] < e['after_time']: return False
    return True

def assign(cfg, x):
    if excluded(cfg, x): return 'EXCLUDED', ''
    if key(x) in (cfg.get('reassign') or {}): return cfg['reassign'][key(x)], ''
    ev = next((e for e in cfg['events'] if match(e, x)), None)
    if ev: return ev['id'], ev.get('trip', '')
    return 'everyday-' + (x['when'][:7] if x['when'] else 'undated'), ''

def run(project):
    p = common.load(project)
    rows = common.read_csv(p.dir / 'inventory_scored.csv')
    for x in rows: x['event'], x['trip'] = assign(p.cfg, x)
    common.write_csv(p.dir / 'assigned.csv', rows)
    return collections.Counter(x['event'] for x in rows)

if __name__ == '__main__':
    for k, v in sorted(run(sys.argv[1] if len(sys.argv) > 1 else '.').items()): print(f'{v:4d}  {k}')
