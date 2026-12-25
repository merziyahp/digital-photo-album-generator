"""Local export and reversible CSS previews."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED

from . import build_site, common
from .project import LOCK


class MissingMedia(ValueError):
    def __init__(self, files):
        self.files = files
        super().__init__('Reconnect the photo folder or export without: ' + ', '.join(files))


def export(folder, destination, *, allow_missing=False):
    folder, destination = Path(folder), Path(destination)
    if destination.suffix.lower() != '.zip':
        raise ValueError('Choose a ZIP filename for the album.')
    with LOCK, TemporaryDirectory(dir=folder) as temporary:
        staging = Path(temporary)
        render = build_site.run(folder, final=True, output=staging, portable=True)
        if render['skipped'] and not allow_missing:
            raise MissingMedia(render['skipped'])
        if not render['sources'] and not any(section.get('lines') or section.get('quotes') for section in render['sections']):
            raise ValueError('Include a photo or some story text before downloading the album.')
        destination.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
            pending = Path(handle.name)
        try:
            with ZipFile(pending, 'w', compression=ZIP_STORED) as archive:
                archive.write(staging / 'index.html', 'index.html')
                archive.writestr('Open album.html', '<!doctype html><meta charset="utf-8">'
                                 '<meta http-equiv="refresh" content="0;url=index.html">'
                                 '<a href="index.html">Open album</a>')
                archive.writestr('Read me.txt', 'Unzip the entire folder. Open “Open album.html” in your browser.\n'
                                 'For hosting, upload index.html and the media folder together.\n')
                for path in sorted((staging / 'media').iterdir()):
                    archive.write(path, 'media/' + path.name)
            os.replace(pending, destination)
        finally:
            pending.unlink(missing_ok=True)
    return destination


def preview(folder, css_file):
    folder = Path(folder)
    with LOCK:
        css = build_site.read_theme(css_file)
        common.write_text(folder / 'design-preview.css', css)
        out = folder / '_site' / 'design-preview'
        build_site.run(folder, final=True, output=out, portable=True, theme=css)
        return out / 'index.html'


def apply_design(folder, restore=False):
    folder = Path(folder)
    current = folder / 'design.css'
    candidate = folder / ('design-previous.css' if restore else 'design-preview.css')
    with LOCK:
        if not candidate.is_file():
            raise ValueError('There is no design to apply or restore.')
        css = build_site.read_theme(candidate)
        previous = build_site.read_theme(current)
        build_site.run(folder, theme=css)
        common.write_text(folder / 'design-previous.css', previous)
        common.write_text(current, css)
    return folder / '_site' / 'story' / 'index.html'
