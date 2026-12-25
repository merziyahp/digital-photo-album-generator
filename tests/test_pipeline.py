import subprocess, json, os, shutil
from pathlib import Path
import subprocess, pytest
from PIL import Image
from conftest import photo
from photo_story import rescan, build_site, finalize, common, publish

SNOW1, SNOW2 = 'Snow/20260125_120000.jpg', 'Snow/20260126_130000.jpg'
ZOO, VID = 'Zoo/20260331_100000.jpg', 'Zoo/20260331_110000.mp4'

def picks(proj, events):
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': k, 'picks': v} for k, v in events.items()]}))

def pick(f, role='still', **kw):
    return {'file': f, 'role': role, 'star': False, **kw}

def candidates(proj):
    c = json.loads((proj / 'candidates.json').read_text())
    return {e['id']: e for e in c['events']}

def test_scan_reads_photo_root_from_events_yaml(project):
    proj, root = project
    r = rescan.run(proj)
    assert r['total'] == 4 and r['new'] == [] and r['missing'] == []   # first scan flags nothing
    assert {i['id'] for i in candidates(proj)['zoo']['items']} == {ZOO, VID}
    assert (proj / 'picker.html').exists()

def test_rescan_flags_new_and_missing_and_keeps_missing_tile(project):
    proj, root = project
    rescan.run(proj)
    photo(root / 'Zoo' / '20260331_120000.jpg', 9)
    (root / SNOW2).unlink()
    r = rescan.run(proj)
    assert r['new'] == ['Zoo/20260331_120000.jpg'] and r['missing'] == [SNOW2]
    gone = [i for i in candidates(proj)['snow']['items'] if i['id'] == SNOW2]
    assert gone and gone[0]['missing']
    again = rescan.run(proj)     # a rescan with no changes keeps the flags
    assert again['new'] == r['new'] and again['missing'] == r['missing']
    photo(root / SNOW2, 2)
    assert rescan.run(proj)['missing'] == []

def test_rescan_only_reads_changed_files(project, monkeypatch):
    proj, root = project
    rescan.run(proj)
    photo(root / 'Zoo' / '20260331_120000.jpg', 9)
    from photo_story import stage1_metadata
    read = []
    real = stage1_metadata.row
    monkeypatch.setattr(stage1_metadata, 'row', lambda root, p: (read.append(p.name), real(root, p))[1])
    rescan.run(proj)
    assert read == ['20260331_120000.jpg']

def test_rescan_refuses_an_empty_photo_folder(project):
    proj, root = project
    rescan.run(proj)
    shutil.rmtree(root)
    with pytest.raises(SystemExit):
        rescan.run(proj)

def test_default_layout():
    L = build_site.default_solo
    assert L(1, 0) == {0}
    assert L(4, 1) == set()
    assert L(3, 4) == {0, 1, 2}
    assert L(10, 4) == {0, 3, 6, 9}
    assert L(5, 4) == {0, 1, 2, 3, 4}          # never a one-photo collage

def test_site_has_every_event_with_picker_links_and_arrangement(project):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'snow': [pick(SNOW2, layout='collage'), pick(SNOW1, layout='collage', hero=True)],
                 'zoo': [pick(VID, 'play', layout='solo'), pick(ZOO, layout='solo')]})
    site = build_site.run(proj)
    s = {x['id']: x for x in site['sections']}
    assert list(s) == ['snow', 'zoo', 'empty']
    assert s['zoo']['picker'] == '../../picker.html#ev-zoo'
    assert [b['type'] for b in s['zoo']['blocks']] == ['text', 'solo', 'solo', 'text']     # the line above the photos, the quote at the end
    assert [b['media']['kind'] for b in s['zoo']['blocks'] if b['type'] == 'solo'] == ['play', 'photo']
    assert s['zoo']['blocks'][0]['lines'] == ['A day at the zoo.'] and s['zoo']['lines'] == [] and s['zoo']['blocks'][3]['items'][0]['who'] == 'mom' and s['zoo']['quotes'] == []
    col = next(b for b in s['snow']['blocks'] if b['type'] == 'collage')
    assert col['type'] == 'collage' and col['hero'] and col['items'][0]['id'] == SNOW1   # hero leads
    assert s['empty']['blocks'] == []
    out = proj / '_site' / 'story'
    assert (out / 'index.html').exists()
    assert all((out / m).exists() for m in (col['items'][0]['src'], s['zoo']['blocks'][1]['media']['src']))

def test_site_skips_a_missing_file_and_says_so(project):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'snow': [pick(SNOW1), pick(SNOW2)]})
    (root / SNOW2).unlink()
    site = build_site.run(proj)
    assert site['skipped'] == [SNOW2]

@pytest.mark.parametrize('level', ['full', 'archive', 'none'])
def test_finalize_levels(project, level):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'snow': [pick(SNOW1)], 'zoo': [pick(VID, 'loop')]})
    before = (root / SNOW1).read_bytes()
    finalize.run(proj, level)
    kept = proj / 'originals' / SNOW1
    if level == 'full':
        assert kept.read_bytes() == before and (proj / 'originals' / VID).exists()
    if level == 'archive':
        assert max(Image.open(kept).size) == 2400 and (proj / 'originals' / VID).exists()
    if level == 'none':
        assert not (proj / 'originals').exists()
    assert not (proj / 'originals' / SNOW2).exists()           # only what the site uses
    assert (root / SNOW1).read_bytes() == before               # originals never touched
    html = (proj / '_site' / 'story' / 'index.html').read_text()
    assert 'picker.html#ev-' not in html and '"draft": false' in html
    assert json.loads((proj / 'finalized.json').read_text())['level'] == level

def test_finalized_project_still_builds_without_the_photo_folder(project):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'snow': [pick(SNOW1)]})
    finalize.run(proj, 'archive')
    shutil.rmtree(root)
    shutil.rmtree(proj / '_site' / 'story')
    assert build_site.run(proj)['skipped'] == []

def test_apply_picks_writes_titles_and_moves(project):
    proj, root = project
    rescan.run(proj)
    from photo_story import apply_picks
    apply_picks.run(proj, {'title_edits': {'zoo': 'Turtle zoo'}, 'moves': {SNOW1: 'zoo'}})
    assert '## Turtle zoo\n<!-- zoo ·' in (proj / 'story.md').read_text()
    assert common.load(proj).cfg['reassign'][SNOW1] == 'zoo'

def test_a_proposed_photo_keeps_its_tag_after_being_moved(project):
    proj, root = project
    (proj / 'proposals_ai.yaml').write_text(f'snow:\n  pick: [{SNOW1}]\n')
    rescan.run(proj)
    from photo_story import apply_picks
    apply_picks.run(proj, {'moves': {SNOW1: 'zoo'}})
    rescan.run(proj)
    zoo = candidates(proj)['zoo']
    assert [zoo['items'][i]['id'] for i in zoo['ai']['pick']] == [SNOW1]

def test_text_lines_sit_between_solo_photos_when_there_are_fewer_photos_than_lines(project):
    proj, root = project
    rescan.run(proj)
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nTwo.\n\nThree.\n\nFour.\n')
    picks(proj, {'zoo': [pick(ZOO, layout='solo'), pick(VID, 'loop', layout='solo')]})
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    assert [b['type'] for b in z['blocks']] == ['text', 'solo', 'text', 'solo']
    assert [b['lines'] for b in z['blocks'] if b['type'] == 'text'] == [['One.', 'Two.'], ['Three.', 'Four.']]
    assert z['lines'] == []

def zoo_with(project, n):
    proj, root = project
    for i in range(n): photo(root / 'Zoo' / f'20260331_13{i:02d}00.jpg', 20 + i)
    rescan.run(proj)
    return [f'Zoo/20260331_13{i:02d}00.jpg' for i in range(n)]

def zoo_blocks(proj):
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    return [(b['type'], [i['id'][-10:-4] for i in b['items']] if b['type'] == 'collage' else len(b['steps']) if b['type'] == 'scene' else b['media']['id'][-10:-4]) for b in z['blocks'] if b['type'] != 'text']

def test_arranged_order_puts_a_solo_after_the_collage(project):
    proj, root = project
    f = zoo_with(project, 4)
    picks(proj, {'zoo': [pick(f[0], layout='solo'), pick(f[1], layout='collage'), pick(f[2], layout='collage'), pick(f[3], layout='solo')]})
    assert zoo_blocks(proj) == [('solo', '130000'), ('collage', ['130100', '130200']), ('solo', '130300')]

def test_collage_leads_when_its_photo_is_first(project):
    proj, root = project
    f = zoo_with(project, 3)
    picks(proj, {'zoo': [pick(f[0], layout='collage'), pick(f[1], layout='collage'), pick(f[2], layout='solo')]})
    assert [t for t, _ in zoo_blocks(proj)] == ['collage', 'solo']

def test_unarranged_event_ends_on_its_last_photo(project):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nTwo.\n')
    f = zoo_with(project, 6)
    picks(proj, {'zoo': [pick(x) for x in f]})
    kinds = [t for t, _ in zoo_blocks(proj)]
    assert kinds == ['scene', 'collage', 'solo']

def test_text_lines_go_where_the_person_put_them(project):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nTwo.\n\nThree.\n\nFour.\n')
    f = zoo_with(project, 5)
    es = [{'id': 'zoo', 'lines_at': [0, 1, 1, 5], 'picks': [pick(f[0], layout='collage', hero=True), pick(f[1], layout='collage'), pick(f[2], layout='collage'),
                                                           pick(f[3], layout='collage'), pick(f[4], layout='solo')]}]
    (proj / 'picks.json').write_text(json.dumps({'events': es}))
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    shape = [(b['type'], b['lines'] if b['type'] == 'text' else None) for b in z['blocks']]
    assert shape[:5] == [('text', ['One.']), ('solo', None), ('text', ['Two.', 'Three.']), ('collage', None), ('solo', None)]
    assert shape[5] == ('text', ['Four.'])         # text under the last photo
    assert z['blocks'][1]['media']['id'] == f[0] and [i['id'] for i in z['blocks'][3]['items']] == f[1:4]
    assert z['lines'] == []

def test_no_split_when_text_is_not_inside_the_collage(project):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n')
    f = zoo_with(project, 3)
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': 'zoo', 'lines_at': [3], 'picks': [pick(x, layout='collage') for x in f]}]}))
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    assert [b['type'] for b in z['blocks']] == ['collage', 'text']

def anchored(project, anchors, picked):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nTwo.\n')
    f = zoo_with(project, 4)
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': 'zoo', 'lines_after': [None if a is None else f[a] for a in anchors],
                                                             'picks': [pick(f[i], layout='solo') for i in picked]}]}))
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    return [(b['type'], b['lines'] if b['type'] == 'text' else None) for b in z['blocks']]

def test_a_line_follows_its_photo_when_photos_are_reordered(project):
    a = anchored(project, [None, 0], [1, 0, 2])          # line two belongs to photo 0, which now sits second
    assert a == [('text', ['One.']), ('solo', None), ('solo', None), ('text', ['Two.']), ('solo', None)]

def test_a_line_whose_photo_was_unpicked_stays_near_where_it_was(project):
    a = anchored(project, [None, 1], [0, 2, 3])           # photo 1 is gone; line two stays after photo 0, the last one before it in time
    assert a == [('text', ['One.']), ('solo', None), ('text', ['Two.']), ('solo', None), ('solo', None)]

def test_quotes_can_be_written_in_quotation_marks(tmp_path):
    (tmp_path / 's.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nA day.\n\n"I saw a turtle!"\n\nmom: "He was so proud."\n\n“Best day” - dad\n\n> ibraheem: old style still works\n')
    z = build_site.read_story(tmp_path / 's.md')['zoo']
    assert z['lines'] == ['A day.']
    assert [(q['who'], q['text']) for q in z['quotes']] == [('narrator', 'I saw a turtle!'), ('mom', 'He was so proud.'), ('dad', 'Best day'), ('ibraheem', 'old style still works')]
    assert [i['kind'] for i in z['items']] == ['line', 'quote', 'quote', 'quote', 'quote']     # story order

def test_a_quote_can_be_placed_between_photos_like_a_line(project):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nmom: "Look at him go."\n')
    f = zoo_with(project, 3)
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': 'zoo', 'lines_after': [None, f[0]], 'picks': [pick(x, layout='solo') for x in f]}]}))
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    kinds = [(b['type'], [(i['kind'], i['text']) for i in b.get('items', [])] if b['type'] == 'text' else None) for b in z['blocks']]
    assert kinds[0] == ('text', [('line', 'One.')]) and kinds[2] == ('text', [('quote', 'Look at him go.')])
    assert z['quotes'] == []          # not repeated at the end

def test_unplaced_quotes_stay_at_the_end(project):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'zoo': [pick(ZOO)]})
    z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
    last = z['blocks'][-1]
    assert last['type'] == 'text' and last['items'] == [{'kind': 'quote', 'who': 'mom', 'text': 'Hello'}]

def test_site_follows_claudes_proposed_arrangement_until_the_person_arranges(project):
    proj, root = project
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n\nTwo.\n')
    f = zoo_with(project, 4)
    import yaml
    (proj / 'arrangement_ai.yaml').write_text(yaml.safe_dump({'zoo': {'order': [f[1], f[2], f[0]], 'solo': [f[1], f[0]], 'hero': f[2], 'lines_after': [None, f[1]]}}))
    picks(proj, {'zoo': [pick(f[0]), pick(f[1]), pick(f[2]), pick(f[3])]})      # f[3] is a new pick the proposal never saw
    def shape():
        z = {s['id']: s for s in build_site.run(proj)['sections']}['zoo']
        return [(b['type'], b['media']['id'][-10:-4] if b['type'] == 'solo' else b['lines'] if b['type'] == 'text' else len(b['steps']) if b['type'] == 'scene' else [i['id'][-10:-4] for i in b['items']]) for b in z['blocks']]
    assert shape() == [('text', ['One.']), ('solo', '130100'), ('text', ['Two.']), ('solo', '130200'), ('solo', '130000'), ('solo', '130300')]   # one collage photo left on its own shows as a single photo
    picks(proj, {'zoo': [pick(f[0], layout='solo'), pick(f[1], layout='solo')]})     # now the person's arrangement wins
    assert [t for t, *_ in shape()] == ['text', 'solo', 'text', 'solo']      # the proposal no longer applies: the lines sit where the picker shows them

def test_saved_text_edits_rewrite_that_events_story_and_keep_a_backup(project):
    proj, root = project
    rescan.run(proj)
    from photo_story import apply_picks
    before = (proj / 'story.md').read_text()
    apply_picks.run(proj, {'events': [{'id': 'zoo', 'picks': [], 'texts': [
        {'kind': 'line', 'text': 'A turtle day.'}, {'kind': 'quote', 'who': 'Mom', 'text': 'He was "so" proud.'}]}]})
    story = build_site.read_story(proj / 'story.md')
    assert story['zoo']['lines'] == ['A turtle day.'] and story['zoo']['quotes'] == [{'who': 'mom', 'text': 'He was "so" proud.'}]
    assert story['snow']['lines'] == ['Snow came.']                       # other events untouched
    assert '<!-- zoo · 2026-03-31 · 2 files -->' in (proj / 'story.md').read_text()
    assert list((proj / 'story_history').glob('*.md'))[0].read_text() == before

def test_text_edits_for_an_event_with_no_section_add_one(project):
    proj, root = project
    from photo_story import apply_picks
    apply_picks.run(proj, {'events': [{'id': 'empty', 'title': 'Nothing yet', 'picks': [], 'texts': [{'kind': 'line', 'text': 'Now something.'}]}]})
    assert build_site.read_story(proj / 'story.md')['empty']['lines'] == ['Now something.']

def test_an_unchanged_save_leaves_story_md_alone(project):
    proj, root = project
    from photo_story import apply_picks
    before = (proj / 'story.md').read_text()
    apply_picks.run(proj, {'events': [{'id': 'zoo', 'picks': []}], 'title_edits': {}})
    assert (proj / 'story.md').read_text() == before and not (proj / 'story_history').exists()

def test_a_hidden_event_is_left_off_the_site_but_its_picks_stay(project):
    proj, root = project
    rescan.run(proj)
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': 'snow', 'hidden': True, 'picks': [pick(SNOW1, star=True)]}, {'id': 'zoo', 'picks': [pick(ZOO, star=True)]}]}))
    site = build_site.run(proj)
    assert [s['id'] for s in site['sections']] == ['zoo', 'empty']
    assert [m['id'] for m in site['reel']] == [ZOO]                       # its star is out of the opening reel too
    assert json.loads((proj / 'picks.json').read_text())['events'][0]['picks']

def test_a_trip_heading_moves_to_the_first_visible_event(project):
    proj, root = project
    import yaml
    cfg = yaml.safe_load((proj / 'events.yaml').read_text())
    for e in cfg['events'][:2]: e['trip'] = 'jan'
    cfg['trips'] = {'jan': {'heading': 'Trip', 'dates': 'soon'}}
    (proj / 'events.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    rescan.run(proj)
    (proj / 'picks.json').write_text(json.dumps({'events': [{'id': 'snow', 'hidden': True, 'picks': []}, {'id': 'zoo', 'picks': []}]}))
    s = {x['id']: x for x in build_site.run(proj)['sections']}
    assert s['zoo']['trip'] == {'title': 'Trip', 'dates': 'soon'}


def test_every_project_has_a_misc_event_without_asking(project):
    from photo_story import common
    proj, root = project
    events = common.load(proj).cfg['events']
    assert events[-1] == {'id': 'misc', 'title': 'Misc', 'last': True}
    (proj / 'events.yaml').write_text((proj / 'events.yaml').read_text() + '- {id: misc, title: Family and friends, last: true}\n')
    events = common.load(proj).cfg['events']
    assert [e['title'] for e in events if e['id'] == 'misc'] == ['Family and friends']      # your own wins


def test_text_or_a_solo_photo_starts_a_new_collage_and_nothing_moves(project):
    proj, root = project
    for i in range(6): photo(root / 'Zoo' / f'20260331_13{i:02d}00.jpg', 20 + i)
    (proj / 'story.md').write_text('## Zoo\n<!-- zoo · 2026-03-31 · 6 files -->\n\nBreak here.\n')
    rescan.run(proj)
    f = [f'Zoo/20260331_13{i:02d}00.jpg' for i in range(6)]
    layout = ['collage', 'collage', 'collage', 'collage', 'solo', 'collage']
    es = [{'id': 'zoo', 'lines_after': [f[1]], 'picks': [pick(x, layout=l) for x, l in zip(f, layout)]}]
    es[0]['picks'][3]['hero'] = True
    (proj / 'picks.json').write_text(json.dumps({'events': es}))
    z = next(s for s in build_site.run(proj)['sections'] if s['id'] == 'zoo')
    short = lambda i: i['id'][-10:-4]
    assert [(b['type'], [short(i) for i in b['items']] if b['type'] == 'collage' else b['lines'] if b['type'] == 'text' else short(b['media'])) for b in z['blocks']] == [
        ('collage', ['130000', '130100']), ('text', ['Break here.']), ('collage', ['130300', '130200']),     # the hero leads its own collage
        ('solo', '130400'), ('solo', '130500')]                                                             # one photo is shown on its own


def test_a_long_video_is_squeezed_to_fit_the_host(project, monkeypatch):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'zoo': [dict(pick('Zoo/20260331_110000.mp4', role='play'), kind='video')]})
    site = proj / '_site/story'
    def played():
        z = next(s for s in build_site.run(proj)['sections'] if s['id'] == 'zoo')
        return site / next(b['media']['src'] for b in z['blocks'] if b['type'] == 'solo')
    big = played().stat().st_size
    monkeypatch.setattr(build_site, 'MAX_FILE', big // 2)
    assert played().stat().st_size <= big // 2       # also replaces a copy made before the limit


def test_the_site_carries_a_password_gate(project, tmp_path):
    proj, root = project
    rescan.run(proj)
    build_site.run(proj)
    gate = proj / '_site/story/_worker.js'
    assert gate.exists()
    (tmp_path / 'gate.mjs').write_text(gate.read_text())
    (tmp_path / 'try.mjs').write_text('''
import gate from './gate.mjs';
const ASSETS = {fetch: async () => new Response('photos')};
const call = (env, init, url = 'https://x.test/media/a.jpg') => gate.fetch(new Request(url, init), {ASSETS, ...env});
const login = (env, password) => call(env, {method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: new URLSearchParams({password})}, 'https://x.test/');
const env = {PASSWORD: ' mango:tree '};
const locked = await call(env);
const wrong = await login(env, 'wrong');
const right = await login(env, 'mango:tree');
const cookie = right.headers.get('Set-Cookie');
const inside = await call(env, {headers: {Cookie: cookie.split(';')[0]}});
const forged = await call(env, {headers: {Cookie: 'album=nonsense'}});
const changed = await call({PASSWORD: 'new'}, {headers: {Cookie: cookie.split(';')[0]}});
console.log(JSON.stringify({codes: [locked.status, wrong.status, right.status, inside.status, forged.status, changed.status, (await login({}, '')).status],
  popup: locked.headers.get('WWW-Authenticate'), form: (await locked.text()).includes('type="password"'), cookie}));
''')
    node = shutil.which('node')
    if not node: pytest.skip('needs node')
    r = subprocess.run([node, str(tmp_path / 'try.mjs')], capture_output=True, text=True, check=True)
    got = json.loads(r.stdout)
    assert got['codes'] == [401, 401, 303, 200, 401, 401, 401]        # changing the password signs everyone out
    assert got['popup'] is None and got['form']                       # a page, not the browser's pop-up
    assert all(x in got['cookie'] for x in ('HttpOnly', 'Secure', 'Max-Age'))

def test_a_renamed_postcard_event_shows_the_new_name(project):
    proj, root = project
    rescan.run(proj)
    y = proj / 'events.yaml'
    cfg = common.load_yaml(y)
    next(e for e in cfg['events'] if e['id'] == 'zoo')['aside'] = 'Meanwhile, Mom'
    import yaml; y.write_text(yaml.safe_dump(cfg))
    title = lambda: next(s for s in build_site.run(proj)['sections'] if s['id'] == 'zoo')['title']
    picks(proj, {'zoo': [pick(ZOO)]})
    assert title() == 'Meanwhile, Mom'
    data = json.loads((proj / 'picks.json').read_text())
    (proj / 'picks.json').write_text(json.dumps({**data, 'title_edits': {'zoo': 'Chicago'}}))
    assert title() == 'Chicago'

def test_publish_is_opt_in_and_uploads_the_finished_site(project, monkeypatch):
    proj, root = project
    rescan.run(proj)
    picks(proj, {'zoo': [pick(ZOO)]})
    assert publish.target(common.load(proj)) is None
    with pytest.raises(ValueError, match='not set up'):
        publish.run(proj)
    import yaml
    y = proj / 'events.yaml'; cfg = common.load_yaml(y); cfg.setdefault('site', {})['publish'] = {'cloudflare': 'my-album'}; y.write_text(yaml.safe_dump(cfg))
    calls, real = [], subprocess.run
    def fake(cmd, *a, **kw):
        if 'wrangler' not in cmd: return real(cmd, *a, **kw)      # ffmpeg still runs
        calls.append(cmd); return subprocess.CompletedProcess(cmd, 0, 'ok', '')
    monkeypatch.setattr(publish.subprocess, 'run', fake)
    monkeypatch.setattr(publish.shutil, 'which', lambda n: '/usr/bin/npx')
    assert publish.run(proj)['url'] == 'https://my-album.pages.dev/'
    assert calls[0][calls[0].index('--project-name') + 1] == 'my-album'
    assert json.loads((proj / '_site/story/story.json').read_text())['draft'] is False
