from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from photo_story import common, project as albums, serve, sharing
from conftest import photo


def test_new_folder_has_a_draft_and_reuses_cached_scores(tmp_path):
    source = tmp_path / 'Year in Photos'
    photo(source / '20260103_100000.jpg', 1, (640, 480))
    photo(source / 'Weekend' / '20260206_100000.jpg', 2, (640, 480))
    (source / 'bad.jpg').write_bytes(b'not an image')
    before = {p: sha256(p.read_bytes()).digest() for p in source.rglob('*.jpg')}
    folder = albums.create(source, tmp_path / 'album')
    data = albums.read_json(folder / 'candidates.json', {})
    assert data['unreadable'] == ['bad.jpg']
    assert {'Weekend', 'Jan 3'} <= {e['title'] for e in data['events']}
    assert 'Year in Photos' in (folder / '_site/story/index.html').read_text(encoding='utf-8')
    with patch('photo_story.stage2_3_dedupe_quality.score', side_effect=AssertionError('decoded unchanged photo')):
        albums.scan(folder)
    assert before == {p: sha256(p.read_bytes()).digest() for p in source.rglob('*.jpg')}


def test_bulk_move_persists_new_chapter_without_losing_other_picks(project):
    folder, root = project
    albums.prepare(folder)
    data = albums.read_json(folder / 'picks.json', {})
    files = ['Snow/20260125_120000.jpg', 'Snow/20260126_130000.jpg']
    new = 'chapter-test-batch'
    picks = [item for e in data['events'] for item in e['picks'] if item['file'] in files]
    assert picks
    for e in data['events']:
        e['picks'] = [item for item in e['picks'] if item['file'] not in files]
    data['new_chapters'] = {new: 'A snowy weekend'}
    data['moves'] = {file: new for file in files}
    data['events'].append({'id': new, 'picks': picks, 'title': 'A snowy weekend'})
    albums.save(folder, data)
    albums.scan(folder)
    rows = {common.key(r): r['event'] for r in common.read_csv(folder / 'assigned.csv')}
    assert all(rows[file] == new for file in files)
    assert 'A snowy weekend' in (folder / '_site/story/index.html').read_text(encoding='utf-8')
    assert all((root / file).is_file() for file in files)


def test_bad_move_rolls_back_the_entire_edit(project):
    folder, _ = project
    albums.prepare(folder)
    before = {name: (folder / name).read_bytes() for name in albums.STATE_FILES}
    data = albums.read_json(folder / 'picks.json', {})
    data['moves'] = {'Snow/20260125_120000.jpg': 'zoo', 'no-such-file.jpg': 'zoo'}
    with pytest.raises(ValueError, match='destination'):
        albums.save(folder, data)
    assert before == {name: (folder / name).read_bytes() for name in albums.STATE_FILES}


def test_caption_save_does_not_regenerate_catalog(project):
    folder, _ = project
    albums.prepare(folder)
    data = albums.read_json(folder / 'picks.json', {})
    event = next(e for e in data['events'] if e['id'] == 'snow')
    event['texts'] = [{'kind': 'line', 'text': 'A new caption.'}]
    with patch('photo_story.stage4_prepare.run', side_effect=AssertionError('unexpected candidate rebuild')):
        albums.save(folder, data)
    assert 'A new caption.' in (folder / '_site/story/index.html').read_text(encoding='utf-8')


def test_export_is_portable_and_failed_reexport_keeps_old_zip(project, tmp_path):
    folder, root = project
    albums.prepare(folder)
    archive = sharing.export(folder, tmp_path / 'album.zip')
    good = archive.read_bytes()
    with ZipFile(archive) as zip:
        assert {'index.html', 'Open album.html', 'Read me.txt'} <= set(zip.namelist())
        html = zip.read('index.html').decode()
        assert 'Snow/20260125' not in html and str(root) not in html
        assert 'fonts.googleapis' not in html and '/api/' not in html and 'ai-setup-guide' not in html
        assert any(path.endswith('.mp4') for path in zip.namelist())
        assert not any(path.endswith('.json') or path.endswith('_worker.js') for path in zip.namelist())
    file = next(x['file'] for evt in albums.read_json(folder / 'picks.json', {})['events'] for x in evt['picks'])
    (root / file).unlink()
    with pytest.raises(sharing.MissingMedia):
        sharing.export(folder, archive)
    assert archive.read_bytes() == good
    sharing.export(folder, archive, allow_missing=True)


def test_design_preview_does_not_change_the_saved_story(project, tmp_path):
    folder, _ = project
    albums.prepare(folder)
    path = folder / '_site/story/index.html'
    original = path.read_bytes()
    files = {name: (folder / name).read_bytes() for name in ('picks.json', 'story.md', 'events.yaml')}
    css = tmp_path / 'proposal.css'
    css.write_text(':root { --paper: #d1dbea; }', encoding='utf-8')
    preview = sharing.preview(folder, css)
    assert '#d1dbea' in preview.read_text(encoding='utf-8')
    assert path.read_bytes() == original
    sharing.apply_design(folder)
    assert '#d1dbea' in path.read_text(encoding='utf-8')
    assert files == {name: (folder / name).read_bytes() for name in files}
    sharing.apply_design(folder, restore=True)
    assert '#d1dbea' not in path.read_text(encoding='utf-8')


@pytest.mark.parametrize('platform', ['darwin', 'win32'])
def test_desktop_ai_setup_finds_bundled_catalogs_and_quotes_paths(tmp_path, monkeypatch, platform):
    resources = tmp_path / "Photo Story's Resources"
    root = resources / 'ai-setup'
    repo = Path(serve.__file__).resolve().parents[1]
    for name in ('.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json',
                 'plugins/photo-story/plugin.json', 'plugins/photo-story/skills/photo-story/SKILL.md'):
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((repo / name).read_bytes())

    executable = tmp_path / "Family's Photo Story"
    with monkeypatch.context() as environment:
        environment.setattr(serve.sys, 'frozen', True, raising=False)
        environment.setattr(serve.sys, '_MEIPASS', str(resources), raising=False)
        environment.setattr(serve.sys, 'platform', platform)
        environment.setattr(serve.sys, 'executable', str(executable))
        setup = serve.plugin_setup()
        command = serve.app_command()

    assert setup['folder'] == str(root)
    assert setup['instructions'] == str(root / 'plugins/photo-story/skills/photo-story/SKILL.md')
    assert setup['claude'].startswith('claude plugin install photo-story --marketplace ')
    if platform == 'win32':
        assert setup['terminal'] == 'PowerShell' and "Story''s Resources" in setup['codex']
        assert command.startswith("& '") and "Family''s Photo Story" in command
    else:
        from shlex import split
        assert setup['terminal'] == 'Terminal'
        assert split(setup['codex']) == ['codex', 'plugin', 'marketplace', 'add', str(root)]
        assert split(setup['claude'])[-1] == str(root)
        assert split(command) == [str(executable)]


def test_show_album_folder_uses_the_current_project(project):
    proj, original_photos = project
    request = object.__new__(serve.handler(proj))
    request.path = '/api/show-album-folder'
    request.headers = {'Host': 'localhost', 'Content-Length': '2'}
    request.rfile = BytesIO(b'{}')
    responses = []
    request.reply = lambda status, body: responses.append((status, body))

    with patch('photo_story.serve.show_album_folder') as open_folder:
        request.do_POST()
        assert responses.pop()[0] == 403
        open_folder.assert_not_called()

        body = json.dumps({'folder': str(original_photos)}).encode()
        request.headers.update({'X-Photo-Story': '1', 'Content-Length': str(len(body))})
        request.rfile = BytesIO(body)
        request.do_POST()
        assert responses.pop() == (200, {'opened': True})
        open_folder.assert_called_once_with(proj.resolve())
