"""Stage 4 prep: web previews (photos 900px, video posters) + per-event candidate list with near-dup groups collapsed.
Usage: stage4_prepare.py <project>   (writes <project>/previews and candidates.json)
Incremental: existing previews are skipped."""
import sys, os, csv, json, subprocess, yaml, collections
from PIL import Image, ImageOps
from . import common, assign_events
from .common import key
def event_start(cfg, eid):
    dates = [str(e['from']) for e in cfg['events'] if e['id'] == eid and 'from' in e]
    return min(dates) if dates else '9'

def run(project):
    p = common.load(project)
    root, out = str(p.root), str(p.dir)
    os.makedirs(f'{out}/previews', exist_ok=True)
    missing = {key(x): x for x in common.read_csv(p.dir / 'missing.csv')}
    rows = [x for x in common.read_csv(p.dir / 'assigned.csv') if x['event'] != 'EXCLUDED']
    for x in missing.values():          # still shown, flagged, so a pick is never silently lost
        x['event'], x['trip'] = assign_events.assign(p.cfg, x)
        if x['event'] != 'EXCLUDED': rows.append(x)
    grp = {}
    for x in common.read_csv(p.dir / 'near_duplicates.csv'): grp[f"{x['folder']}/{x['file']}"] = (x['group'], x['role'])
    unreadable = []
    for x in rows:
        pn = f"{out}/previews/{common.preview_name(x)}"; x['preview'] = 'previews/' + common.preview_name(x)
        if os.path.exists(pn) or key(x) in missing: continue
        src = os.path.join(root, x['folder'], x['file'])
        if x['kind'] == 'video':
            for ss in ('1', '0'):
                subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-ss', ss, '-i', src, '-frames:v', '1', '-vf', 'scale=900:-2', '-q:v', '4', pn])
                if os.path.exists(pn): break
        else:
            try:
                with Image.open(src) as original:
                    original.draft('RGB', (1000, 1000))
                    im = ImageOps.exif_transpose(original).convert('RGB')
                im.thumbnail((900, 900))
                im.info.clear()
                im.save(pn, quality=78)
            except (OSError, ValueError, Image.DecompressionBombError):
                pass
        if not os.path.exists(pn):
            unreadable.append(key(x))
    unreadable_ids = set(unreadable)
    rows = [x for x in rows if key(x) not in unreadable_ids]
    cfg = p.cfg
    order, titles, meta = [], {}, {}
    for e in cfg['events']:
        if e['id'] not in titles: order.append(e['id']); titles[e['id']] = e['title']; meta[e['id']] = {k: e[k] for k in ('trip', 'max_picks', 'memory', 'last') if k in e}
    by = collections.defaultdict(list)
    for x in rows: by[x['event']].append(x)
    events = []
    for e in cfg['events']:           # an event with nothing in it still appears
        by[e['id']] += []
    for eid in sorted(by, key=lambda k: (bool(meta.get(k, {}).get('last')), min((x['when'] for x in by[k] if x['when']), default=event_start(cfg, k)))):
        items, seen = [], {}
        for x in sorted(by[eid], key=lambda x: x['when'] or ''):
            g = grp.get(key(x))
            it = dict(id=key(x), preview=x['preview'], kind=x['kind'], when=x['when'],
                      duration=x['duration'], w=x['w'], h=x['h'],
                      whatsapp=x['src_guess'] == 'whatsapp' and x.get('when_src') != 'exif')
            if key(x) in missing: it['missing'] = True
            if g and not it.get('missing'):
                gid = eid + ':' + g[0]
                if gid in seen:
                    seen[gid]['alts'].append(it)
                    if g[1] == 'keep':  # promote the keeper to be the tile
                        t = seen[gid]; alts = t['alts']; t2 = dict(it); t2['alts'] = [dict({k: v for k, v in t.items() if k != 'alts'})] + [a for a in alts if a['id'] != it['id']]
                        items[items.index(t)] = t2; seen[gid] = t2
                    continue
                it['alts'] = []; seen[gid] = it
            else: it['alts'] = []
            items.append(it)
        import calendar
        # series: consecutive photos <=60s apart with similar framing become one tile (flipbook-able)
        import imagehash, datetime as D
        PH = {key(x): x['phash'] for x in rows}
        merged = []
        for it in items:
            prev = merged[-1] if merged else None
            if prev and it['kind'] == 'photo' and prev['kind'] == 'photo' and it['when'] and prev['when'] and not it['whatsapp'] and not prev['whatsapp']:  # WhatsApp has no real time
                last = (prev['alts'][-1] if prev['alts'] else prev)
                gap = (D.datetime.fromisoformat(it['when']) - D.datetime.fromisoformat(last['when'])).total_seconds()
                a, b = PH.get(it['id']), PH.get(last['id'])
                if a and b and ((0 <= gap <= 20 and imagehash.hex_to_hash(a) - imagehash.hex_to_hash(b) <= 32) or (0 <= gap <= 60 and imagehash.hex_to_hash(a) - imagehash.hex_to_hash(b) <= 24)):
                    prev['alts'].append({k: v for k, v in it.items() if k != 'alts'}); prev['alts'] += it['alts']; prev['series'] = True
                    continue
            merged.append(it)
        items = merged
        title = titles.get(eid) or ('Date unknown' if eid == 'everyday-undated' else
                                    calendar.month_name[int(eid[-2:])] + ', in between' if eid.startswith('everyday-2') else eid)
        events.append(dict(id=eid, title=title, files=len(by[eid]), items=items, **meta.get(eid, {})))
    pp = os.path.join(out, 'proposals_ai.yaml')
    prop = common.load_yaml(pp)
    for e in events: e['ai'] = {'pick': [], 'loop': [], 'play': [], 'flip': [], 'star': [], 'ver': {}}
    where = {}                                  # across all events: a moved file keeps its proposal
    for e in events:
        for i, it in enumerate(e['items']):
            where[it['id']] = (e, i, None)
            for k, a in enumerate(it['alts']): where[a['id']] = (e, i, k)
    for proposed in prop.values():
        for role, files in (proposed or {}).items():
            for f in files:
                if f not in where: print('proposal not found', f); continue
                e, i, k = where[f]
                if i not in e['ai'][role]: e['ai'][role].append(i)
                if k is not None and role != 'flip': e['ai']['ver'][i] = k
    arr_path = p.dir / 'arrangement_ai.yaml'
    for e in events:        # Claude's proposed order, layout, hero and text anchors; the picker shows it until the person changes the event
        a = (common.load_yaml(arr_path) or {}).get(e['id'])
        if a: e['arr_ai'] = {'order': a.get('order', []), 'solo': a.get('solo', []), 'hero': a.get('hero'), 'lines_after': a.get('lines_after')}
    common.write_text(p.dir / 'candidates.json', json.dumps(dict(project=cfg.get('project','project'),
        project_title=cfg.get('project_title',''), year=cfg['year'], events=events, unreadable=unreadable), indent=1))
    print(len(events), 'events,', sum(len(e['items']) for e in events), 'tiles from', len(rows), 'files')

if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '.')
