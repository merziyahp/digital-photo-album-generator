"""Turn someone's account of their year into a draft: named chapters with starter picks."""

from collections import Counter
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

import yaml

from . import apply_picks, assign_events, build_picker, common, project, stage4_prepare


def _files(folder):
    data = project.read_json(Path(folder) / 'candidates.json', {})
    if not data:
        raise ValueError('Build a draft first.')
    return [x for e in data['events'] for item in e['items'] for x in [item, *item['alts']]]


def timeline(folder, day=None):
    """Dates, counts and folder names, so a story can be matched without looking at photos."""
    files = sorted(_files(folder), key=lambda x: (x['when'] or '', x['id']))
    if day:
        return {'files': [{'file': x['id'], 'when': x['when'], 'kind': x['kind']}
                          for x in files if (x['when'][:10] or 'undated') == day]}
    days = {}
    for x in files:
        days.setdefault(x['when'][:10] or 'undated', []).append(x['id'])
    return {'days': [{'date': d, 'count': len(ids),
                      'folders': sorted({i.rsplit('/', 1)[0] for i in ids if '/' in i}),
                      'examples': ids[:3]} for d, ids in days.items()]}


def _chapters(plan, known):
    chapters = plan.get('chapters') if isinstance(plan, dict) else None
    if not isinstance(chapters, list) or not chapters:
        raise ValueError('A story plan needs a list of chapters.')
    events, moves, notes = [], {}, {}
    for c in chapters:
        title = ' '.join(str(c.get('title') or '').split()) if isinstance(c, dict) else ''
        if not 1 <= len(title) <= 120:
            raise ValueError('Every chapter needs a name of 1 to 120 characters.')
        event = {'id': f'story-{uuid4().hex[:8]}', 'title': title}
        files = c.get('files') or []
        if c.get('from'):
            start, end = date.fromisoformat(str(c['from'])), date.fromisoformat(str(c.get('to') or c['from']))
            if end < start:
                raise ValueError(f'"{title}" ends before it starts.')
            event.update({'from': start.isoformat(), 'to': end.isoformat()})
        elif not files:
            raise ValueError(f'"{title}" needs dates or files.')
        unknown = [f for f in files if f not in known]
        if unknown:
            raise ValueError('These files are not in the album: ' + ', '.join(map(str, unknown[:5])))
        moves.update({f: event['id'] for f in files})
        if c.get('note'):
            notes[event['id']] = str(c['note'])
        events.append(event)
    return events, moves, notes


def apply(folder, plan):
    folder = Path(folder)
    names = project.STATE_FILES
    with project.LOCK, project.transaction(folder, names) as old:
        p = common.load(folder)
        events, moves, notes = _chapters(plan, {x['id'] for x in _files(folder)})
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        for name in ('events.yaml', 'picks.json'):
            if old[name] is not None:
                with common.atomic_output(folder / 'story_history' / f'{stamp}-{name}', binary=True) as stream:
                    stream.write(old[name])

        cfg = common.load_yaml(folder / 'events.yaml')
        cfg['events'] = events
        kept = {f: target for f, target in (cfg.get('reassign') or {}).items() if target == 'misc'}
        cfg['reassign'] = {**kept, **moves}
        common.write_text(folder / 'events.yaml', yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
        if notes:
            path = folder / 'story.md'
            story = path.read_text(encoding='utf-8') if path.is_file() else ''
            for event in events:
                if event['id'] in notes:
                    story = apply_picks.set_texts(story, event['id'], [{'kind': 'line', 'text': notes[event['id']]}],
                                                  event['title'])
            common.write_text(path, story)

        assign_events.run(folder)
        stage4_prepare.run(folder)
        picks = project.starter_picks(folder)
        planned = {e['id'] for e in events}
        counts = Counter()
        for entry in picks['events']:
            counts[entry['id']] = len(entry['picks'])
            if entry['id'] not in planned:      # kept in the editor, left off the album
                entry.update({'picks': [], 'hidden': True})
        empty = [e['title'] for e in events if not counts[e['id']]]
        if empty:
            raise ValueError('No photos found for: ' + ', '.join(empty))
        project.write_json(folder / 'picks.json', picks)
        build_picker.run(folder)
        project.prepare(folder)
    return {'chapters': [{'id': e['id'], 'title': e['title'], 'picked': counts[e['id']]} for e in events]}
