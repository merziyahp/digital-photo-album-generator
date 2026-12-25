"""Build <project>/picker.html from candidates.json, with the saved picks and rescan flags embedded,
so it works from file:// and from the local app. Usage: build_picker.py <project>
LEGACY = index->id map of an older picker the person already used, so browser-saved picks carry over."""
import sys, json
from pathlib import Path
from . import common, build_site

def embed(value):
    return json.dumps(value).replace('<', '\\u003c')   # a title must not be able to close the script tag

def run(project):
    p = common.load(project)
    read = lambda name, default: json.loads((p.dir / name).read_text()) if (p.dir / name).exists() else default
    d = read('candidates.json', None)
    story = build_site.read_story(p.dir / 'story.md', ((p.cfg.get('site') or {}).get('title') or 'child').split()[0].lower())
    for e in d['events']:
        words = story.get(e['id'], {})
        e['title'] = words.get('title') or e['title']
        e['texts'] = words.get('items', [])           # narration lines and quotes, in story order
        e['lines'] = len(words.get('lines', []))
    d['root'] = p.root.as_uri()
    d['speaker'] = ((p.cfg.get('site') or {}).get('title') or 'child').split()[0].lower()
    d['modern'] = p.cfg.get('editor_layout') != 'classic'
    d['trips'] = {k: v.get('title', k) for k, v in (p.cfg.get('trips') or {}).items()}
    legacy = None
    L = read('candidates_v2_legacy.json', None)
    if L: legacy = {e['id']: [{'id': it['id'], 'alts': [a['id'] for a in it['alts']]} for it in e['items']] for e in L['events']}
    assets = Path(__file__).with_name('assets')
    html = ((assets / 'picker_template.html').read_text(encoding='utf-8')
            .replace('/*SAVED*/null', embed(read('picks.json', None)))
            .replace('/*SCAN*/null', embed(read('scan.json', None)))
            .replace('/*LEGACY*/null', embed(legacy))
            .replace('/*DATA*/null', embed(d)))
    if (assets / 'editor.css').exists():
        html = html.replace('/*EDITOR_CSS*/', (assets / 'editor.css').read_text(encoding='utf-8'))
    if (assets / 'editor.js').exists():
        html = html.replace('/*EDITOR_JS*/', (assets / 'editor.js').read_text(encoding='utf-8'))
    common.write_text(p.dir / 'picker.html', html)
    return len(html) // 1024

if __name__ == '__main__':
    print('picker.html', run(sys.argv[1] if len(sys.argv) > 1 else '.'), 'KB')
