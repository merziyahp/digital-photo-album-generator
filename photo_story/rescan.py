"""Rescan the photo folder: read only new or changed files, regroup, rebuild the picker,
and flag what appeared or disappeared. Picks, stars, titles and arrangement are keyed by file, so they stay.
Usage: rescan.py <project>"""
import sys, json, datetime
from . import common, stage1_metadata, stage2_3_dedupe_quality, assign_events, stage4_prepare, build_picker

def run(project):
    p = common.load(project)
    before = common.read_csv(p.dir / 'inventory.csv')
    if not p.root.is_dir() or not any(stage1_metadata.media_files(p.root)):
        sys.exit(f'No photos found in {p.root}. Is the drive or folder available? Nothing was changed.')
    gone_before = common.read_csv(p.dir / 'missing.csv')        # their old rows, so their tiles can still show
    rows = stage1_metadata.scan(p.root, before)
    now = {common.key(r): r for r in rows}
    old = {common.key(r): r for r in before}
    # a file replaced under the same name must not keep its old preview
    for k, r in now.items():
        if k in old and (str(r['bytes']), r['mtime']) != (str(old[k]['bytes']), old[k]['mtime']):
            (p.dir / 'previews' / common.preview_name(r)).unlink(missing_ok=True)

    scored = {common.key(r): r for r in common.read_csv(p.dir / 'assigned.csv')}
    missing = {common.key(r): r for r in gone_before if common.key(r) not in now}
    for k in old:
        if k not in now and k in scored: missing[k] = scored[k]
    returned = {common.key(r) for r in gone_before} & set(now)
    new = sorted(set(now) - set(old) - returned) if before else []
    gone_now = sorted(set(missing) - {common.key(r) for r in gone_before})

    flags_file = p.dir / 'scan.json'
    last = json.loads(flags_file.read_text()) if flags_file.exists() else {'new': []}
    if not new and not gone_now and not returned: new = [k for k in last['new'] if k in now]   # keep flags on a no-op rescan
    flags = {'at': datetime.datetime.now().isoformat(timespec='seconds'), 'total': len(rows), 'new': new, 'missing': sorted(missing)}

    common.write_csv(p.dir / 'inventory.csv', rows)
    common.write_csv(p.dir / 'missing.csv', list(missing.values()), list(next(iter(missing.values())).keys()) if missing else None)
    common.write_text(flags_file, json.dumps(flags, indent=1))
    scored_rows = common.read_csv(p.dir / 'inventory_scored.csv')
    stamps = lambda data: {(common.key(r), str(r['bytes']), r['mtime']) for r in data}
    if stamps(rows) != stamps(scored_rows) or not (p.dir / 'near_duplicates.csv').is_file():
        stage2_3_dedupe_quality.run(p.dir)
    assign_events.run(p.dir)
    stage4_prepare.run(p.dir)
    build_picker.run(p.dir)
    return flags

if __name__ == '__main__':
    r = run(sys.argv[1] if len(sys.argv) > 1 else '.')
    print(f"{r['total']} files · {len(r['new'])} new · {len(r['missing'])} missing")
    for k in r['new']: print('  new    ', k)
    for k in r['missing']: print('  missing', k)
