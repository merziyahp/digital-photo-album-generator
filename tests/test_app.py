"""Drive the real picker and site in a browser, against a tiny project."""
import json, threading
import re
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright
from conftest import photo
from photo_story import rescan, serve, build_site

@pytest.fixture
def app(project):
    proj, root = project
    rescan.run(proj)
    srv = serve.make_server(proj, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 1200, 'height': 900})
        # The local album tests exercise behavior with fallback fonts.
        page.route(re.compile(r'^https://fonts\.(googleapis|gstatic)\.com/'), lambda route: route.abort())
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        yield proj, root, page, f'http://127.0.0.1:{srv.server_port}', errors
        browser.close()
    srv.shutdown()

def saved(proj):
    return {e['id']: e['picks'] for e in json.loads((proj / 'picks.json').read_text())['events']}

def save(page):
    page.click('#save'); page.wait_for_selector('#mtitle:text("Saved")', timeout=60000); page.click('#mclose')

def test_pick_arrange_save_rescan_finalize(app):
    proj, root, page, url, errors = app
    page.goto(url)
    for i in (0, 1): page.locator('#ev-snow .t').nth(i).click()
    page.locator('#ev-snow .t .star').nth(1).click()
    tiles = page.locator('#ev-snow .a')
    assert tiles.count() == 2
    tiles.nth(1).locator('.left').click()                      # reorder
    assert tiles.nth(0).get_attribute('data-id').endswith('20260126_130000.jpg')
    tiles.nth(0).locator('.own').click()
    tiles.nth(1).locator('.hero').click()
    save(page)
    a, b = saved(proj)['snow']
    assert (a['file'], a['layout'], a['star']) == ('Snow/20260126_130000.jpg', 'solo', True)
    assert (b['layout'], b['hero']) == ('collage', True)
    page.reload()                          # survives a reload, even with an empty browser
    page.evaluate('localStorage.clear()'); page.reload()
    assert page.locator('#ev-snow .a').nth(0).get_attribute('data-id').endswith('20260126_130000.jpg')

    photo(root / 'Zoo' / '20260331_120000.jpg', 9)
    page.click('#rescan')
    page.wait_for_selector('#ev-zoo .tag.new', state='attached', timeout=60000)
    assert '1 new, 0 missing' in page.inner_text('#scan')
    assert page.locator('#ev-snow .t.on').count() == 2          # picks kept

    page.get_by_text('Album files', exact=True).click()
    page.get_by_role('button', name='Archive album').click()
    page.get_by_role('button', name='Website only').click()
    page.wait_for_selector('#mtitle:text("Finalized")', timeout=60000)
    assert json.loads((proj / 'finalized.json').read_text())['level'] == 'none'
    page.click('#mclose')
    save(page)
    assert errors == []


def test_modern_picker_shows_album_folder_and_archive_choices(app, monkeypatch):
    from unittest.mock import Mock
    import yaml
    from photo_story import build_picker

    proj, _, page, url, errors = app
    config = proj / 'events.yaml'
    data = yaml.safe_load(config.read_text(encoding='utf-8'))
    data.pop('editor_layout', None)
    config.write_text(yaml.safe_dump(data, sort_keys=False), encoding='utf-8')
    build_picker.run(proj)
    open_folder = Mock()
    monkeypatch.setattr(serve, 'show_album_folder', open_folder)

    page.goto(url)
    assert page.locator('body.modern').is_visible()
    page.get_by_text('Album files', exact=True).click()
    page.get_by_role('button', name='Show album folder').click()
    page.locator('#toast:text("Opened album folder")').wait_for()
    open_folder.assert_called_once_with(proj.resolve())
    page.get_by_text('Album files', exact=True).click()
    page.get_by_role('button', name='Archive album').click()
    for name in ('Full copies', 'Archive (2400px)', 'Website only'):
        assert page.get_by_role('button', name=name, exact=True).is_visible()
    assert errors == []


def test_site_links_back_to_the_picker(app):
    proj, root, page, url, errors = app
    page.goto(url)
    page.locator('#ev-snow .t').nth(0).click()
    page.click('#ev-zoo .toggle'); page.locator('#ev-zoo .t').nth(0).click()
    save(page)
    page.goto(url + '/_site/story/index.html')
    page.locator('#ev-zoo a.adjust').click()
    page.wait_for_url('**/picker.html#ev-zoo')
    assert page.locator('#ev-zoo .t').nth(0).is_visible()
    assert errors == []

def test_a_plain_cross_site_post_is_refused(app):
    proj, root, page, url, errors = app
    r = page.request.post(url + '/api/finalize', data={'level': 'none'})
    assert r.status == 403 and not (proj / 'finalized.json').exists()

def test_files_outside_the_project_are_not_served(app):
    proj, root, page, url, errors = app
    assert page.request.get(url + '/photos/..%2f..%2fproj%2fevents.yaml').status == 404

def test_a_text_line_can_be_placed_between_photos(app):
    proj, root, page, url, errors = app
    (proj / 'story.md').write_text('## Snow\n<!-- snow · 2026-01-25 · 2 files -->\n\nOne.\n\nTwo.\n')
    from photo_story import build_picker; build_picker.run(proj)
    page.goto(url)
    for i in (0, 1): page.locator('#ev-snow .t').nth(i).click()
    assert page.locator('#ev-snow .ln.auto').count() == 2
    page.locator('#ev-snow .ln').nth(1).locator('.dn').click()      # "Two." moves down
    assert page.locator('#ev-snow .ln:not(.auto)').count() == 2
    save(page)
    e = [x for x in json.loads((proj / 'picks.json').read_text())['events'] if x['id'] == 'snow'][0]
    assert e['lines_after'] == [None, 'Snow/20260126_130000.jpg'] and 'draft' not in e
    page.evaluate('localStorage.clear()'); page.reload()
    assert page.locator('#ev-snow .ln:not(.auto)').count() == 2
    assert errors == []

def test_a_quote_appears_as_a_card_and_can_be_placed(app):
    proj, root, page, url, errors = app
    (proj / 'story.md').write_text('## Snow\n<!-- snow · 2026-01-25 · 2 files -->\n\nOne.\n\nmom: "Look at him go."\n')
    from photo_story import build_picker; build_picker.run(proj)
    page.goto(url)
    for i in (0, 1): page.locator('#ev-snow .t').nth(i).click()
    assert page.locator('#ev-snow .ln.quote').count() == 1
    page.locator('#ev-snow .ln.quote .up').click()
    save(page)
    e = [x for x in json.loads((proj / 'picks.json').read_text())['events'] if x['id'] == 'snow'][0]
    assert e['lines_after'] == [None, 'Snow/20260125_120000.jpg']       # the quote now sits below the first photo
    assert errors == []

def test_text_can_be_edited_added_and_deleted_in_arrange(app):
    proj, root, page, url, errors = app
    (proj / 'story.md').write_text('## Snow\n<!-- snow · 2026-01-25 · 2 files -->\n\nOne.\n\nTwo.\n')
    from photo_story import build_picker; build_picker.run(proj)
    page.goto(url)
    for i in (0, 1): page.locator('#ev-snow .t').nth(i).click()
    page.locator('#ev-snow .ln .txt').first.fill('First, rewritten.')
    page.locator('#ev-snow .ln .del').nth(1).click()                       # delete "Two."
    page.locator('#ev-snow .addline').click()
    page.locator('#ev-snow .ln .txt').last.fill('A third thing.')
    page.locator('#ev-snow .addquote').click()
    page.locator('#ev-snow .ln.quote .txt').last.fill('Look at him go.')
    page.locator('#ev-snow .ln.quote .who').last.fill('Mom')
    with page.expect_navigation(timeout=60000): page.click('#save')          # editing text reloads the page from the rewritten file
    page.wait_for_selector('#ev-snow .ln')
    s = (proj / 'story.md').read_text()
    assert 'First, rewritten.' in s and 'Two.' not in s and 'A third thing.' in s and 'mom: "Look at him go."' in s
    assert page.locator('#ev-snow .ln').count() == 3                       # reloaded from the file
    assert errors == []

def test_text_is_read_only_when_the_picker_is_opened_as_a_file(app):
    proj, root, page, url, errors = app
    from photo_story import build_picker; build_picker.run(proj)
    page.goto((proj / 'picker.html').as_uri())
    assert page.locator('#ev-snow .addline').count() == 0

def test_an_event_can_be_hidden_and_shown_again(app):
    proj, root, page, url, errors = app
    page.goto(url)
    page.locator('#ev-snow .t').nth(0).click()
    page.locator('#ev-snow .hide').click()
    assert 'hidden' in page.get_attribute('#ev-snow', 'class')
    save(page)
    snow = [e for e in json.loads((proj / 'picks.json').read_text())['events'] if e['id'] == 'snow'][0]
    assert snow['hidden'] is True and len(snow['picks']) == 1                   # the pick is kept
    ids = [s['id'] for s in json.loads((proj / '_site/story/story.json').read_text())['sections']]
    assert 'snow' not in ids
    page.evaluate('localStorage.clear()'); page.reload()
    assert 'hidden' in page.get_attribute('#ev-snow', 'class')                # remembered from the file
    page.locator('#ev-snow .hide').click(); save(page)
    assert 'snow' in [s['id'] for s in json.loads((proj / '_site/story/story.json').read_text())['sections']]
    assert errors == []

def test_one_event_is_open_with_its_photos_and_arrangement_together(app):
    proj, root, page, url, errors = app
    page.goto(url)
    assert page.locator('#mArr').count() == 0                                  # no separate mode
    page.locator('#ev-snow .t').nth(0).click()
    assert page.locator('#ev-snow .t').nth(0).is_visible() and page.locator('#ev-snow .a').nth(0).is_visible()
    assert page.locator('#ev-snow .addline').is_visible() and not page.locator('#ev-zoo .t').nth(0).is_visible()
    page.click('#ev-zoo .toggle')
    assert page.locator('#ev-zoo .t').nth(0).is_visible() and not page.locator('#ev-snow .t').nth(0).is_visible()
    page.reload()
    assert page.locator('#ev-zoo .t').nth(0).is_visible()                      # reopens where you left it
    page.goto(url + '/picker.html')
    assert page.locator('#ev-zoo .t').nth(0).is_visible()                      # also without the event in the address
    assert page.locator('nav').count() == 0
    page.click('#ev-snow .toggle')
    assert page.locator('#ev-snow .a').nth(0).is_visible()
    assert errors == []

def test_every_event_renders_including_postcards_with_text(app):
    proj, root, page, url, errors = app
    import yaml
    cfg = yaml.safe_load((proj / 'events.yaml').read_text())
    cfg['events'][0]['aside'] = 'Meanwhile, Mom'; cfg['events'][1]['finale'] = True
    (proj / 'events.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    (proj / 'story.md').write_text('## Snow\n<!-- snow · 2026-01-25 · 2 files -->\n\nA postcard line.\n\nmom: "Wish you were here."\n\n## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nOne.\n')
    from photo_story import build_picker, build_site, rescan
    (proj / 'picks.json').write_text(json.dumps({'events': [
        {'id': 'snow', 'picks': [{'file': 'Snow/20260125_120000.jpg', 'role': 'still', 'star': False}, {'file': 'Snow/20260126_130000.jpg', 'role': 'still', 'star': False}]},
        {'id': 'zoo', 'picks': [{'file': 'Zoo/20260331_100000.jpg', 'role': 'still', 'star': False}]}]}))
    build_site.run(proj)
    page.goto((proj / '_site/story/index.html').as_uri())
    page.wait_for_timeout(500)
    ids = page.evaluate("[...document.querySelectorAll('main section.event-block')].map(s => s.id)")
    assert ids == ['ev-snow', 'ev-zoo', 'ev-empty']
    assert 'A postcard line.' in page.inner_text('#ev-snow') and 'Wish you were here.' in page.inner_text('#ev-snow')
    assert errors == []

def test_the_rescan_notice_can_be_dismissed_until_the_next_news(app):
    proj, root, page, url, errors = app
    page.goto(url)
    photo(root / 'Zoo' / '20260331_120000.jpg', 9)
    page.click('#rescan'); page.wait_for_selector('#scan:has-text("1 new")', timeout=60000)
    page.click('#scan .dismiss')
    assert not page.locator('#scan').is_visible()
    page.reload()
    assert not page.locator('#scan').is_visible()                 # stays dismissed
    photo(root / 'Zoo' / '20260331_130000.jpg', 10)
    page.click('#rescan'); page.wait_for_selector('#scan:has-text("1 new")', timeout=60000)
    assert errors == []

def test_arrangement_sits_above_the_photos_and_the_photos_fold_away(app):
    proj, root, page, url, errors = app
    page.set_viewport_size({'width': 500, 'height': 600})
    page.goto(url)
    top = lambda sel: page.locator(sel).first.bounding_box()['y']
    tile = page.locator('#ev-snow .t').nth(0)
    tile.scroll_into_view_if_needed()
    before = tile.bounding_box()['y']
    tile.click()
    assert abs(tile.bounding_box()['y'] - before) < 2                # the photo you tapped stays put
    assert top('#ev-snow .a') < top('#ev-snow .t')
    page.click('#ev-snow .fold')
    assert not tile.is_visible() and page.locator('#ev-snow .a').is_visible()
    page.reload()
    assert not page.locator('#ev-snow .t').nth(0).is_visible()       # remembered for this event
    page.click('#ev-zoo .toggle')
    assert page.locator('#ev-zoo .t').nth(0).is_visible()            # and only for this one
    page.click('#ev-snow .toggle'); page.click('#ev-snow .fold')
    assert page.locator('#ev-snow .t').nth(0).is_visible()
    assert errors == []

def test_video_roles_are_chosen_in_the_arrangement(app):
    proj, root, page, url, errors = app
    page.goto(url); page.click('#ev-zoo .toggle')
    video = page.locator('#ev-zoo .t.vid')
    video.locator('.chk').click()
    assert page.locator('#ev-zoo .t [data-r]').count() == 0                 # nothing to choose in the selector
    assert video.locator('.playv').is_visible()                             # but you can still watch it
    card = page.locator('#ev-zoo .a', has=page.locator('[data-r]'))
    card.locator('[data-r=play]').click()
    assert 'on' in card.locator('[data-r=play]').get_attribute('class')
    save(page)
    assert [p['role'] for p in saved(proj)['zoo']] == ['play']
    assert errors == []

def site_ids(proj):
    return [s['id'] for s in json.loads((proj / '_site/story/story.json').read_text())['sections']]

def page_ids(page):
    return page.evaluate("[...document.querySelectorAll('main section')].map(s => s.id.slice(3))")

def test_events_can_be_reordered_and_the_site_follows(app):
    proj, root, page, url, errors = app
    page.goto(url)
    assert page_ids(page) == ['snow', 'zoo', 'empty', 'misc']
    page.click('#ev-snow .toggle')                                              # all closed
    page.drag_and_drop('#ev-zoo .grip', '#ev-snow .eh', target_position={'x': 200, 'y': 3})
    assert page_ids(page) == ['zoo', 'snow', 'empty', 'misc']
    page.locator('#ev-empty .grip').press('ArrowUp')                             # without a mouse
    assert page_ids(page) == ['zoo', 'empty', 'snow', 'misc']
    page.reload()
    assert page_ids(page) == ['zoo', 'empty', 'snow', 'misc']
    save(page)
    assert site_ids(proj) == ['zoo', 'empty', 'snow']
    page.evaluate('localStorage.clear()'); page.reload()
    assert page_ids(page) == ['zoo', 'empty', 'snow', 'misc']                            # remembered from the file
    assert errors == []

def test_a_misc_event_stays_last_and_off_the_site_until_it_has_photos(app):
    proj, root, page, url, errors = app
    import yaml
    cfg = yaml.safe_load((proj / 'events.yaml').read_text())
    cfg['events'].insert(0, {'id': 'misc', 'title': 'Misc', 'last': True})     # wherever it is written
    (proj / 'events.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    rescan.run(proj)
    page.goto(url)
    assert page_ids(page) == ['snow', 'zoo', 'empty', 'misc']
    save(page)
    assert 'misc' not in site_ids(proj)
    page.locator('#ev-snow .t').nth(0).click()
    page.locator('#ev-snow .t .zoom').nth(0).click()
    page.select_option('#lbMove', 'misc'); page.click('#lbClose')
    with page.expect_response('**/api/save', timeout=60000): page.click('#save')
    page.wait_for_timeout(1500)
    assert page_ids(page) == ['snow', 'zoo', 'empty', 'misc']                   # still last with an early photo in it
    assert site_ids(proj)[-1] == 'misc'
    assert json.loads((proj / '_site/story/story.json').read_text())['sections'][-1]['date'] == ''
    assert errors == []

def test_an_event_can_be_moved_somewhere_off_screen(app):
    proj, root, page, url, errors = app
    page.set_viewport_size({'width': 900, 'height': 320})
    page.goto(url); page.click('#ev-snow .toggle')
    page.evaluate('document.body.style.paddingBottom = "1500px"; scrollTo(0, 0)')
    a = page.locator('#ev-snow .grip').bounding_box()
    page.mouse.move(a['x'] + 5, a['y'] + 5); page.mouse.down()
    for i in range(12): page.mouse.move(400 + i % 2, 315); page.wait_for_timeout(30)      # held at the bottom edge
    assert page.evaluate('scrollY') > 100
    page.mouse.up()

def test_clicking_the_grip_moves_an_event_without_dragging(app):
    proj, root, page, url, errors = app
    page.goto(url)
    page.click('#ev-snow .grip'); page.select_option('#ev-snow .moveto', 'zoo')
    assert page_ids(page) == ['zoo', 'snow', 'empty', 'misc']
    page.click('#ev-snow .grip'); page.select_option('#ev-snow .moveto', '')             # to the start
    assert page_ids(page) == ['snow', 'zoo', 'empty', 'misc']
    assert not page.locator('#ev-snow .moveto').is_visible()
    assert errors == []

def test_misc_is_last_even_if_an_old_order_says_otherwise():
    events = [{'id': 'a'}, {'id': 'b'}, {'id': 'misc', 'last': True}]
    assert [e['id'] for e in build_site.in_order(events, ['misc', 'b', 'a'])] == ['b', 'a', 'misc']

def test_a_text_only_event_shows_its_words_and_no_missing_photos_notice(app):
    proj, root, page, url, errors = app
    import yaml
    cfg = yaml.safe_load((proj / 'events.yaml').read_text())
    cfg['events'].append({'id': 'job', 'title': 'A new job'})      # no dates, no folder: words only
    (proj / 'events.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    (proj / 'story.md').write_text('## A new job\n<!-- job ·  -->\n\nA step into next year.\n')
    rescan.run(proj)
    build_site.run(proj)
    page.goto((proj / '_site/story/index.html').as_uri())
    page.wait_for_timeout(500)
    assert 'A step into next year.' in page.inner_text('#ev-job')
    assert page.locator('#ev-job .nophotos').count() == 0
    assert errors == []

def test_the_story_prompt_says_how_to_run_the_app(app):
    proj, root, page, url, errors = app
    build_site.run(proj)
    page.goto(url + '/_site/story/index.html')
    page.click('#open-story')
    page.wait_for_function("document.querySelector('#story-prompt').value.includes('SKILL.md')")
    prompt = page.locator('#story-prompt')
    assert not prompt.is_visible()
    assert '-m photo_story' in prompt.input_value()
    assert json.dumps(str(proj.resolve()), ensure_ascii=False) in prompt.input_value()
    page.locator('#story-panel').get_by_text('View full prompt', exact=True).click()
    assert prompt.is_visible()
    assert errors == []


def test_story_and_design_offer_the_same_optional_ai_setup(app):
    proj, _, page, url, errors = app
    build_site.run(proj)
    page.goto(url + '/_site/story/index.html')
    guide = page.get_by_role('region', name='Set up AI help')
    for name in ('story', 'design'):
        page.click('#open-' + name)
        panel = page.locator('#' + name + '-panel')
        if name == 'design':
            panel.get_by_label('Album look').select_option(label='Travel magazine')
        prompt = panel.get_by_label(name.capitalize() + ' prompt')
        setup = panel.get_by_role('button', name='Step 1. Set up AI help')
        assert panel.get_by_role('heading', name='Step 2.', exact=False).is_visible()
        assert setup.evaluate("(button) => Boolean(button.compareDocumentPosition(button.closest('section').querySelector('h2')) & Node.DOCUMENT_POSITION_FOLLOWING)")
        setup.click()
        original = prompt.input_value()
        assert original and guide.is_visible() and not panel.is_visible()
        host = guide.get_by_label('Which tool do you use?')
        host.select_option('codex')
        assert guide.get_by_label('Plugin setup folder').input_value() == serve.plugin_setup()['folder']
        assert 'Codex’s left sidebar' in guide.inner_text()
        assert not guide.get_by_label('Claude Code setup command').is_visible()
        host.select_option('claude')
        assert guide.get_by_label('Claude Code setup command').input_value().startswith('claude plugin install photo-story')
        assert guide.get_by_label('Album folder').input_value() == str(proj.resolve())
        assert not guide.get_by_label('Plugin setup folder').is_visible()
        guide.get_by_role('button', name=f'Back to {name} prompt').click()
        assert panel.is_visible() and not guide.is_visible()
        assert prompt.input_value() == original and serve.app_command() in original
        page.click('#open-' + name)
    assert errors == []


def test_ai_prompts_include_fallback_commands_when_the_guide_is_missing(app):
    proj, _, page, url, errors = app
    build_site.run(proj)
    page.route('**/api/design', lambda route: route.fulfill(
        json={'project': str(proj), 'command': serve.app_command(), 'setup': None}))
    page.goto(url + '/_site/story/index.html')
    for name, command in (('story', 'apply-story'), ('design', 'preview-design')):
        page.click('#open-' + name)
        page.locator('#copy-' + name + ':enabled').wait_for()
        assert command in page.locator('#' + name + '-prompt').input_value()
        page.click('#open-' + name)
    assert errors == []
