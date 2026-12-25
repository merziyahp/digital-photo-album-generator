"""Shared by all three skills: where a project lives, where its photos are, and how files are named.
A project is a folder with events.yaml; events.yaml -> photo_root says where the photos are."""
import csv
from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import SimpleNamespace
import yaml

def load(project):
    d = Path(project).resolve()
    if not (d / 'events.yaml').exists(): raise ValueError(f'No events.yaml in {d}')
    cfg = load_yaml(d / 'events.yaml')
    if not cfg.get('photo_root'): raise ValueError('events.yaml needs a photo_root folder.')
    events = cfg.setdefault('events', [])
    if not any(e['id'] == 'misc' for e in events):      # every project has a place for photos that belong nowhere else
        events.append({'id': 'misc', 'title': 'Misc', 'last': True})
    root = Path(cfg['photo_root']).expanduser()
    return SimpleNamespace(dir=d, cfg=cfg, root=(root if root.is_absolute() else d / root).resolve())

def key(row):
    return row['file'] if row['folder'] == '.' else f"{row['folder']}/{row['file']}"

def source(p, k):
    """The photo itself: in the photo folder, or in the project's finalized copies."""
    for base in (p.root, p.dir / 'originals'):
        target = (base / k).resolve()
        if target.is_relative_to(base.resolve()) and target.is_file():
            return target
    return None

def preview_name(row):
    return (row['folder'] + '__' + row['file']).replace(' ', '_').replace("'", '') + '.jpg'

def read_csv(path):
    if not Path(path).exists(): return []
    with open(path, newline='', encoding='utf-8') as f: return list(csv.DictReader(f))

def write_csv(path, rows, fields=None):
    fields = fields or (list(rows[0].keys()) if rows else ['folder', 'file'])
    with atomic_output(path, newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)

def load_yaml(path):
    return (yaml.safe_load(Path(path).read_text(encoding='utf-8')) or {}) if Path(path).exists() else {}


@contextmanager
def atomic_output(path, *, binary=False, **options):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = {'mode': 'wb'} if binary else {'mode': 'w', 'encoding': 'utf-8'}
    with NamedTemporaryFile(dir=path.parent, delete=False, **mode, **options) as stream:
        temporary = Path(stream.name)
        try:
            yield stream
            stream.close()
            os.replace(temporary, path)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)


def write_text(path, value):
    with atomic_output(path) as stream:
        stream.write(value)
