"""Shared project creation and edit operations for the app and the CLI."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
from threading import RLock
from uuid import uuid4

import yaml

from . import apply_picks, assign_events, build_picker, build_site, common, rescan, stage1_metadata, stage4_prepare

LOCK = RLock()
STATE_FILES = ('events.yaml', 'picks.json', 'story.md', 'assigned.csv', 'candidates.json', 'picker.html')
SCAN_FILES = STATE_FILES + ('inventory.csv', 'inventory_scored.csv', 'missing.csv', 'scan.json',
                            'near_duplicates.csv', 'exact_duplicates.csv')


def read_json(path, fallback):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else fallback


def write_json(path, data):
    common.write_text(path, json.dumps(data, indent=1, ensure_ascii=False))


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:55] or 'album'


@contextmanager
def transaction(folder, names=STATE_FILES):
    folder = Path(folder)
    snapshot = {name: (folder / name).read_bytes() if (folder / name).is_file() else None
                for name in names}
    try:
        yield snapshot
    except BaseException:
        for name, data in snapshot.items():
            path = folder / name
            if data is None:
                path.unlink(missing_ok=True)
            elif not path.is_file() or path.read_bytes() != data:
                with common.atomic_output(path, binary=True) as stream:
                    stream.write(data)
        raise


def initial_chapters(rows):
    folders = sorted({r['folder'] for r in rows if r['folder'] != '.'})
    events = [{'id': f'folder-{index}', 'title': Path(folder).name, 'folder': folder}
              for index, folder in enumerate(folders, 1)]
    days = sorted({datetime.fromisoformat(r['when']).date() for r in rows
                   if r['folder'] == '.' and r['when'] and r['src_guess'] != 'whatsapp'})
    groups = []
    for day in days:
        if not groups or day - groups[-1][-1] > timedelta(days=1) or day - groups[-1][0] > timedelta(days=6):
            groups.append([])
        groups[-1].append(day)
    for group in groups:
        start, end = group[0], group[-1]
        label = f'{start:%b} {start.day}'
        if start != end:
            label += f'–{end.day}' if start.month == end.month else f'–{end:%b} {end.day}'
        events.append({'id': f'days-{start}', 'title': label, 'folder': '.',
                       'from': start.isoformat(), 'to': end.isoformat()})
    return events


def starter_picks(folder):
    data = read_json(folder / 'candidates.json', {})
    events = []
    filled = sum(1 for e in data['events'] if e['items'])
    for event in data['events']:
        picks = []
        tiles = [t for t in event['items'] if not t.get('missing')]
        limit = min(8, max(1, 100 // max(1, filled)), len(tiles))
        for i in range(limit):
            tile = tiles[i * len(tiles) // limit]
            picks.append({'file': tile['id'], 'kind': tile['kind'],
                          'role': 'play' if tile['kind'] == 'video' else 'still', 'star': False})
        events.append({'id': event['id'], 'title': event['title'], 'picks': picks})
    first = next((pick for event in events for pick in event['picks'] if pick['kind'] == 'photo'), None)
    if first:
        first['star'] = True
    return {'version': 4, 'saved': datetime.now().astimezone().isoformat(), 'events': events}


def create(source, folder, title=None, progress=lambda _: None):
    source, folder = Path(source).expanduser().resolve(), Path(folder).expanduser().resolve()
    if not source.is_dir():
        raise ValueError('Choose a folder containing photos or videos.')
    if folder.is_relative_to(source):
        raise ValueError('Choose a project location outside the original photo folder.')
    if folder.exists():
        raise ValueError('That project folder already exists. Open it or choose a new project name.')
    progress('Reading dates from the photo folder…')
    rows = stage1_metadata.scan(source)
    if not rows:
        raise ValueError('This folder has no supported photos or videos.')
    folder.mkdir(parents=True)
    dated = [r['when'][:4] for r in rows if r['when']]
    title = (title or source.name or 'Photo album').strip()
    config = {'project': f'{slug(title)}-{uuid4().hex[:8]}', 'project_title': title,
              'year': int(max(dated)) if dated else datetime.now().year,
              'photo_root': str(source), 'events': initial_chapters(rows), 'reassign': {}}
    common.write_text(folder / 'events.yaml', yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    common.write_csv(folder / 'inventory.csv', rows)
    progress('Grouping photos and preparing previews…')
    rescan.run(folder)
    if not any(e['items'] for e in read_json(folder / 'candidates.json', {})['events']):
        raise ValueError('Photo Story could not open any files in this folder. Try JPEG or PNG photos.')
    write_json(folder / 'picks.json', starter_picks(folder))
    progress('Building your draft album…')
    prepare(folder)
    return folder


def prepare(folder):
    folder = common.load(folder).dir
    with LOCK:
        if not (folder / 'candidates.json').is_file():
            rescan.run(folder)
        if not (folder / 'picks.json').is_file():
            write_json(folder / 'picks.json', starter_picks(folder))
        build_picker.run(folder)
        return build_site.run(folder)


def _validate_edit(folder, picks, p):
    if not isinstance(picks.get('events'), list) or any(not isinstance(e, dict) or not isinstance(e.get('picks'), list)
                                                       for e in picks['events']):
        raise ValueError('This is not a Photo Story picks file.')
    known = {e['id'] for e in p.cfg['events']}
    candidates = read_json(folder / 'candidates.json', {'events': []})['events']
    known.update(e['id'] for e in candidates)
    paths = {x['id'] for e in candidates for item in e['items'] for x in [item, *item['alts']]}
    new = picks.get('new_chapters') or {}
    moves = picks.get('moves') or {}
    if not isinstance(new, dict) or not isinstance(moves, dict):
        raise ValueError('Invalid chapter edits.')
    for eid, title in new.items():
        if eid in known or not re.fullmatch(r'chapter-[a-z0-9-]{1,60}', eid) or not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
            raise ValueError('Use a new chapter name between 1 and 120 characters.')
    known.update(new)
    if any(file not in paths or not isinstance(target, str) or target not in known for file, target in moves.items()):
        raise ValueError('A moved photo or destination no longer exists. Refresh the picker and try again.')
    return new, moves


def save(folder, picks):
    folder = Path(folder)
    with LOCK, transaction(folder) as old:
        return _save(folder, deepcopy(picks), old)


def _save(folder, picks, old):
    p = common.load(folder)
    current = json.loads(old['picks.json']) if old['picks.json'] is not None else {}
    if 'base_saved' in picks and picks.pop('base_saved') != (current.get('saved') or ''):
        raise ValueError('The album changed since you opened it. Open the latest draft and review your edits again.')
    new, moves = _validate_edit(folder, picks, p)
    before = p.cfg.get('reassign') or {}
    grouping_changed = bool(new) or any(before.get(path) != target for path, target in moves.items())
    if old['picks.json'] is not None:
        name = datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json'
        with common.atomic_output(folder / 'picks_history' / name, binary=True) as stream:
            stream.write(old['picks.json'])
    if new:
        cfg = common.load_yaml(folder / 'events.yaml')
        cfg.setdefault('events', []).extend({'id': eid, 'title': title.strip()} for eid, title in new.items())
        common.write_text(folder / 'events.yaml', yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    apply_picks.run(folder, picks)
    for e in picks['events']:
        e.pop('texts', None)
    picks.pop('new_chapters', None)
    write_json(folder / 'picks.json', picks)
    if grouping_changed:
        assign_events.run(folder)
        stage4_prepare.run(folder)
    build_picker.run(folder)
    return {'events': len(build_site.run(folder)['sections'])}


def scan(folder):
    folder = Path(folder)
    with LOCK, transaction(folder, SCAN_FILES):
        flags = rescan.run(folder)
        build_site.run(folder)
        return flags


def default_library():
    import os
    import sys

    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'Photo Story' / 'Albums'
    if sys.platform == 'win32':
        return Path(os.getenv('LOCALAPPDATA', str(Path.home()))) / 'Photo Story' / 'Albums'
    return Path(os.getenv('XDG_DATA_HOME', str(Path.home() / '.local' / 'share'))) / 'photo-story' / 'albums'


def new_location(source, library=None):
    source = Path(source).expanduser().resolve()
    fingerprint = hashlib.sha256(str(source).encode('utf-8')).hexdigest()[:12]
    return (Path(library) if library is not None else default_library()) / f'{slug(source.name)}-{fingerprint}'
