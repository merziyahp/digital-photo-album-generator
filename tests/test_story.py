import json

import pytest

from photo_story import project as session, rescan, story_draft


@pytest.fixture
def album(project):
    proj, root = project
    rescan.run(proj)
    session.prepare(proj)
    return proj


def picks(proj):
    return {e['id']: e for e in json.loads((proj / 'picks.json').read_text(encoding='utf-8'))['events']}


def test_timeline_lists_days(album):
    days = story_draft.timeline(album)['days']
    assert [d['date'] for d in days] == ['2026-01-25', '2026-01-26', '2026-03-31']
    assert days[2]['count'] == 2 and days[2]['folders'] == ['Zoo']


def test_story_becomes_chapters_with_photos_picked(album):
    result = story_draft.apply(album, {'chapters': [
        {'title': 'First snow', 'from': '2026-01-25', 'to': '2026-01-26', 'note': 'It finally snowed.'},
        {'title': 'The giraffe', 'files': ['Zoo/20260331_100000.jpg']}]})
    snow, zoo = [c['id'] for c in result['chapters']]
    chosen = picks(album)
    assert len(chosen[snow]['picks']) == 2 and not chosen[snow].get('hidden')
    assert [p['file'] for p in chosen[zoo]['picks']] == ['Zoo/20260331_100000.jpg']
    assert all(e.get('hidden') for i, e in chosen.items() if i not in (snow, zoo))
    page = (album / '_site/story/index.html').read_text(encoding='utf-8')
    assert 'First snow' in page and 'It finally snowed.' in page and 'in between' not in page
    assert list((album / 'story_history').glob('*-picks.json'))


@pytest.mark.parametrize('chapter', [
    {'title': 'Nothing there', 'from': '2025-01-01'},
    {'title': 'Unknown file', 'files': ['nope.jpg']},
    {'title': 'No dates or files'},
    {'title': 'Backwards', 'from': '2026-02-01', 'to': '2026-01-01'},
])
def test_a_bad_plan_changes_nothing(album, chapter):
    before = {n: (album / n).read_bytes() for n in ('events.yaml', 'picks.json')}
    with pytest.raises(ValueError):
        story_draft.apply(album, {'chapters': [chapter]})
    assert before == {n: (album / n).read_bytes() for n in before}
