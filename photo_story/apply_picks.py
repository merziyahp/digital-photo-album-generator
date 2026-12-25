"""Write the picker's title edits and moves back into story.md and events.yaml, so they stick for every future run.
Usage: apply_picks.py <project> [picks.json]"""
import sys, json, re, shutil, datetime
from pathlib import Path
from . import common

def paragraph(t):
    if t['kind'] == 'quote': return f"{' '.join(t['who'].split()).lower() or 'narrator'}: \"{' '.join(t['text'].split())}\""
    return ' '.join(t['text'].split())

def set_texts(story, eid, texts, title, files=''):
    """Replace one event's narration lines and quotes in story.md, keeping its heading, id line and any notes."""
    body = '\n\n'.join(paragraph(t) for t in texts if ' '.join(t['text'].split()))
    m = re.search(r'^(## .*\n<!-- ' + re.escape(eid) + r' ·.*?-->\n)(.*?)(?=^## |\Z)', story, flags=re.M | re.S)
    if not m: return story.rstrip('\n') + f'\n\n## {title}\n<!-- {eid} · {files} -->\n\n{body}\n'
    notes = ''.join(n + '\n\n' for n in re.findall(r'<!--.*?-->', m.group(2), flags=re.S))
    return story[:m.start()] + m.group(1) + '\n' + notes + (body + '\n\n' if body else '') + story[m.end():]

def run(project, picks):
    p = common.load(project)
    story_p, ev_p = p.dir / 'story.md', p.dir / 'events.yaml'
    story = story_p.read_text() if story_p.exists() else ''
    for eid, title in (picks.get('title_edits') or {}).items():
        title = ' '.join(title.split())
        story = re.sub(r'^## .*\n(<!-- ' + re.escape(eid) + r' ·)', lambda m: f'## {title}\n{m.group(1)}', story, flags=re.M)
    changed = [e for e in picks.get('events', []) if e.get('texts') is not None]
    if changed and story_p.exists():      # your words: keep the earlier version
        (p.dir / 'story_history').mkdir(exist_ok=True)
        shutil.copy2(story_p, p.dir / 'story_history' / f'{datetime.datetime.now():%Y%m%d-%H%M%S-%f}.md')
    for e in changed: story = set_texts(story, e['id'], e['texts'], e.get('title') or e['id'])
    if story and (not story_p.exists() or story != story_p.read_text(encoding='utf-8')):
        common.write_text(story_p, story)
    ev = ev_p.read_text()
    for f, target in (picks.get('moves') or {}).items():
        line = f'  {json.dumps(f, ensure_ascii=False)}: {target}   # moved in the picker\n'
        old = re.compile(r'^  "?' + re.escape(f) + r'"?:.*\n', re.M)
        if old.search(ev): ev = old.sub(lambda m: line, ev)
        elif re.search(r'^reassign: *(\{\})? *$', ev, re.M): ev = re.sub(r'^reassign: *(\{\})? *$\n?', lambda m: 'reassign:\n' + line, ev, count=1, flags=re.M)
        else: ev += 'reassign:\n' + line
    if ev != ev_p.read_text(encoding='utf-8'):
        common.write_text(ev_p, ev)

if __name__ == '__main__':
    project = sys.argv[1] if len(sys.argv) > 1 else '.'
    src = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(project) / 'picks.json'
    run(project, json.loads(src.read_text()))
