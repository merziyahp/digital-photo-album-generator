"""Generate the story site for every event from picks.json (with arrangement) + story.md + events.yaml.
Writes <project>/_site/story/. Usage: build_site.py <project> [--final]
Draft builds link each event back to the picker. --final drops the links and the Draft badge."""
import sys, os, re, json, math, hashlib, shutil, subprocess, datetime as D
from pathlib import Path
from PIL import Image, ImageOps
from . import common

QUOTE_FORMS = (                                    # how a quote can be written in story.md
    (re.compile(r'^>\s*([^:]+):\s*(.+)$'), lambda m: (m[1], m[2])),                            # > name: text
    (re.compile(r'^([A-Za-z][\w ]{0,24}):\s*["\u201c](.+?)["\u201d]$'), lambda m: (m[1], m[2])),  # name: "text"
    (re.compile(r'^["\u201c](.+?)["\u201d]\s*(?:[-\u2013\u2014]+\s*(.+))?$'), lambda m: (m[2], m[1])),  # "text" - name
)

def parse_quote(line, speaker):
    for rx, parts in QUOTE_FORMS:
        m = rx.match(line)
        if m:
            who, text = parts(m)
            return {'who': (who or speaker).strip().lower(), 'text': text.strip()}

def read_story(path, speaker='narrator'):
    """'## Title' / '<!-- id · … -->' / one paragraph = one narration line / a quote = a speech bubble.
    items = lines and quotes in the order they are written; the picker and the site place them as one list."""
    events = {}
    if not Path(path).exists(): return events
    for chunk in re.split(r'^## ', Path(path).read_text(), flags=re.M)[1:]:
        title, _, body = chunk.partition('\n')
        m = re.search(r'<!--\s*([\w-]+)\s*·.*?-->', body)
        if not m: continue
        ev = events[m.group(1)] = {'title': title.strip(), 'lines': [], 'quotes': [], 'items': []}
        for block in re.split(r'\n\s*\n', re.sub(r'<!--.*?-->', '', body, flags=re.S)):
            para = []
            for line in filter(None, (l.strip() for l in block.split('\n'))):
                q = parse_quote(line, speaker)
                if q: ev['quotes'].append(q); ev['items'].append({'kind': 'quote', **q})
                else: para.append(line)
            if para:
                ev['lines'].append(' '.join(para)); ev['items'].append({'kind': 'line', 'text': ev['lines'][-1]})
    return events

def default_solo(n, lines):
    """Which of n picks stand on their own when nobody has arranged them. picker_template.html has the same rule."""
    if n == 1: return {0}
    if lines < 2 or n < 2: return set()
    k = min(n, lines)
    if n - k == 1: k = n                      # never a one-photo collage
    return {math.floor(i * (n - 1) / (k - 1) + .5) for i in range(k)}

MAX_FILE = 24 * 1024 * 1024     # Cloudflare Pages refuses files over 25 MB

class Media:
    """Web copies, made once and keyed by the source file's name, size and time."""
    def __init__(self, p, out, trims, cache=None):
        self.p, self.out, self.trims, self.used, self.sources = p, out, trims, set(), set()
        (out / 'media').mkdir(parents=True, exist_ok=True)
        self.cache = cache

    def name(self, k, src, suffix):
        st = src.stat()
        n = f"media/{hashlib.sha256(f'{k}|{st.st_size}|{st.st_mtime_ns}'.encode()).hexdigest()[:16]}{suffix}"
        self.used.add(n); self.sources.add(k)
        return n

    def ready(self, name):
        target = self.out / name
        if target.is_file():
            return True
        if self.cache and (self.cache / name).is_file():
            try:
                os.link(self.cache / name, target)
            except OSError:
                shutil.copyfile(self.cache / name, target)
            return True
        return False

    def ffmpeg(self, args, target):
        tmp = target.with_name('tmp-' + target.name)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', *args, str(tmp)], check=True)
        os.replace(tmp, target)             # an interrupted build never leaves half a file

    def still(self, k, width=1200):
        src = common.source(self.p, k)
        if src.suffix.lower() in ('.mp4', '.mov', '.m4v'):
            out = self.name(k, src, '_s.jpg')
            if not self.ready(out):
                self.ffmpeg(['-ss', '1' if duration(src) > 1.5 else '0', '-i', str(src), '-frames:v', '1', '-vf', f"scale='min({width},iw)':-2", '-q:v', '4'], self.out / out)
        else:
            out = self.name(k, src, f'_{width}.jpg')
            if not self.ready(out):
                with Image.open(src) as original:
                    original.draft('RGB', (width * 2, width * 2))
                    im = ImageOps.exif_transpose(original).convert('RGB')
                im.thumbnail((width, width * 2))
                im.info.clear()
                temporary = (self.out / out).with_suffix('.tmp')
                im.save(temporary, format='JPEG', quality=80, progressive=True)
                os.replace(temporary, self.out / out)
        with Image.open(self.out / out) as im: w, h = im.size
        return {'kind': 'photo', 'id': k, 'src': out, 'w': w, 'h': h}

    def video(self, k, role):
        src = common.source(self.p, k)
        x264 = ['-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
        if role == 'loop':
            start, length = self.trims.get(k) or (round(max(0, (duration(src) - 4) / 2), 1), 4)
            out = self.name(k, src, f'_{start}-{length}.mp4')
            args = ['-ss', str(start), '-i', str(src), '-t', str(length), '-an', '-map_metadata', '-1', '-map_chapters', '-1', '-vf', 'scale=720:-2', *x264]
            quality = ['-crf', '26']
        else:
            out = self.name(k, src, '_play.mp4')
            args = ['-i', str(src), '-map_metadata', '-1', '-map_chapters', '-1', '-vf', "scale='min(1280,iw)':-2", '-c:a', 'aac', '-b:a', '128k', *x264]
            quality = ['-crf', '26']
        if not self.ready(out): self.ffmpeg(args + quality, self.out / out)
        if (self.out / out).stat().st_size > MAX_FILE:        # a long clip: encode again to a size that fits
            rate = int(MAX_FILE * 8 * .85 / max(duration(src), 1))
            sound = min(96_000, rate // 4)
            self.ffmpeg(args + ['-b:v', str(rate - sound), '-maxrate', str(rate - sound), '-bufsize', str(rate), '-b:a', str(sound)], self.out / out)
        poster = out[:-4] + '.jpg'; self.used.add(poster)
        if not self.ready(poster): self.ffmpeg(['-i', str(self.out / out), '-frames:v', '1', '-q:v', '4'], self.out / poster)
        with Image.open(self.out / poster) as im: w, h = im.size
        return {'kind': role, 'id': k, 'src': out, 'poster': poster, 'w': w, 'h': h}

    def prune(self):
        for f in (self.out / 'media').iterdir():
            if f'media/{f.name}' not in self.used: f.unlink()

def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return 0

def apply_draft(chosen, ai, when):
    """Claude's proposed arrangement, kept in step with the picks: its order for the photos it knew,
    new picks slotted in by time, and 'collage' for anything it did not place. Same rule as the picker."""
    have = {x['file']: x for x in chosen}
    ordered = [have[f] for f in ai.get('order', []) if f in have]
    known = {x['file'] for x in ordered}
    for x in sorted((x for x in chosen if x['file'] not in known), key=lambda x: when(x['file']) or ''):
        w = when(x['file']) or ''
        at = max([k + 1 for k, y in enumerate(ordered) if (when(y['file']) or '') <= w] or [0])
        ordered.insert(at, x)
    solo, hero = set(ai.get('solo', [])), ai.get('hero')
    return [dict(x, layout='solo' if x['file'] in solo else 'collage', hero=x['file'] == hero or None) for x in ordered]

def anchor_position(anchor, chosen, when):
    """Where a line goes: right after its photo, or at the start for None. If the photo is no longer picked,
    right after the last picked photo taken before it."""
    files = [x['file'] for x in chosen]
    if anchor is None: return 0
    if anchor in files: return files.index(anchor) + 1
    w = when(anchor)
    earlier = [k + 1 for k, f in enumerate(files) if w and when(f) and when(f) <= w]
    return max(earlier) if earlier else 0

def in_order(events, order):
    """The person's order of events. One they have not placed goes before the next event that follows it by default."""
    by = {e['id']: e for e in events}
    out = [by[i] for i in order if i in by]
    for k, e in enumerate(events):
        if e in out: continue
        out.insert(next((out.index(x) for x in events[k + 1:] if x in out), len(out)), e)
    return sorted(out, key=lambda e: bool(e.get('last')))      # Misc stays at the end

def date_label(days):
    if not days: return ''
    a, b = min(days), max(days)
    first = f'{a:%b} {a.day}'
    if a == b: return first
    return f'{first} to {b.day}' if a.month == b.month else f'{first} to {b:%b} {b.day}'

def _portable(value):
    if isinstance(value, list):
        return [_portable(item) for item in value]
    if isinstance(value, dict):
        return {k: _portable(v) for k, v in value.items()
                if k != 'skipped' and not (k == 'id' and value.get('kind') in ('photo', 'play', 'loop', 'flip'))}
    return value


def run(project, final=False, *, output=None, portable=False, theme=None):
    p = common.load(project)
    read = lambda name, default: json.loads((p.dir / name).read_text()) if (p.dir / name).exists() else default
    cand = read('candidates.json', None)
    picks = read('picks.json', {'events': []})
    site_cfg = p.cfg.get('site') or {}
    story = read_story(p.dir / 'story.md', (site_cfg.get('title') or 'child').split()[0].lower())
    conf = {}
    for e in p.cfg['events']: conf.setdefault(e['id'], {}).update(e)

    info = {}       # file -> (event it is in now, when)
    for e in cand['events']:
        for it in e['items']:
            for f in [it] + it['alts']: info[f['id']] = (e['id'], f['when'])

    by, skipped, lines_at, anchors = {}, [], {}, {}
    hidden = {e['id'] for e in picks['events'] if e.get('hidden')}      # left off the site; picks and words are kept
    for e in picks['events']:
        if e.get('lines_at') is not None: lines_at[e['id']] = e['lines_at']
        if e.get('lines_after') is not None: anchors[e['id']] = e['lines_after']
        for x in e['picks']:
            if portable and e['id'] in hidden: continue
            if not common.source(p, x['file']): skipped.append(x['file']); continue
            by.setdefault(info.get(x['file'], (e['id'],))[0], []).append(x)

    normal_out = p.dir / '_site' / 'story'
    out = Path(output) if output is not None else normal_out
    trims = common.load_yaml(p.dir / 'trims.yaml')
    drafts = common.load_yaml(p.dir / 'arrangement_ai.yaml')
    media = Media(p, out, trims, cache=normal_out if output is not None else None)
    when = lambda f: info.get(f, ('', ''))[1]

    def item(x):
        f, role = x['file'], x.get('role', 'still')
        if x.get('kind') == 'video' or f.lower().endswith(('.mp4', '.mov', '.m4v')):
            m = media.video(f, role) if role in ('loop', 'play') else media.still(f)
        elif role == 'flipbook' and len([k for k in x.get('frames') or [] if common.source(p, k)]) > 1:
            frames = [media.still(k, 900) for k in x['frames'] if common.source(p, k)]
            m = {'kind': 'flip', 'id': f, 'frames': [s['src'] for s in frames], 'w': frames[0]['w'], 'h': frames[0]['h']}
        else:
            m = media.still(f)
        m['when'] = when(f)
        return m

    sections, last_trip, headed = [], None, set()
    for e in in_order(cand['events'], picks.get('event_order') or []):
        eid, c = e['id'], conf.get(e['id'], {})
        if eid in hidden: continue
        words = story.get(eid, {})
        chosen = by.get(eid, [])
        if c.get('last') and not chosen: continue          # an empty collection is not shown
        if eid in drafts and chosen and not any(x.get('layout') for x in chosen):    # not arranged by the person yet
            chosen = apply_draft(chosen, drafts[eid], when)
            if eid not in anchors and drafts[eid].get('lines_after') is not None: anchors[eid] = drafts[eid]['lines_after']
        lines = words.get('lines', [])
        auto = default_solo(len(chosen), len(lines))
        layout = [x.get('layout') or ('solo' if i in auto else 'collage') for i, x in enumerate(chosen)]
        items = [item(x) for x in chosen]

        collage = [i for i, l in enumerate(layout) if l == 'collage']
        hero = next((i for i in collage if chosen[i].get('hero')), None)
        if hero is None: hero = next((i for i in collage if chosen[i].get('star')), collage[0] if collage else None)
        solos = [i for i, l in enumerate(layout) if l == 'solo']
        narrated = len(solos) >= len(lines) >= 2     # each narration line gets at least one photo

        texts = words.get('items', [])
        placed = lines_at.get(eid) if texts else None
        arranged = any(x.get('layout') for x in chosen)
        if placed is None and texts and (arranged or not narrated):
            # nobody has placed the text: lines spread evenly over the photos, each above its photo, quotes at the end.
            # The picker draws the same positions (linePos in picker_template.html).
            n, nl, li = len(chosen), sum(1 for t in texts if t['kind'] == 'line'), 0
            placed = []
            for t in texts:
                placed.append(n if t['kind'] == 'quote' else math.floor(li * n / nl)); li += t['kind'] == 'line'
        if texts and eid in anchors:       # each line is tied to a photo, so it follows that photo
            placed = [anchor_position(a, chosen, when) for a in anchors[eid]]
        if chosen and (placed is not None or arranged):
            # the arranged order is the page order. Text goes where it was put; a text or a solo photo ends a collage.
            n = len(chosen)
            pos = [min(max(int(q), 0), n) for q in (list(placed or []) + [n] * len(texts))[:len(texts)]]
            at = {}
            for j, q in enumerate(pos): at.setdefault(q, []).append(texts[j])
            blocks, run = [], []

            def end_collage():
                if len(run) == 1: blocks.append({'type': 'solo', 'media': items[run[0]], 'lines': []})
                elif run:
                    lead = (hero if hero in run else next((i for i in run if chosen[i].get('star')), run[0]))
                    order = [lead] + [j for j in run if j != lead]
                    blocks.append({'type': 'collage', 'hero': True, 'bento': len(order) > 6, 'items': [items[j] for j in order]})
                run.clear()

            for q in range(n + 1):
                if q in at:
                    end_collage()
                    blocks.append({'type': 'text', 'items': at[q], 'lines': [i['text'] for i in at[q] if i['kind'] == 'line']})
                if q == n: break
                if layout[q] == 'collage': run.append(q)
                else:
                    end_collage(); blocks.append({'type': 'solo', 'media': items[q], 'lines': []})
            end_collage()
            lines, words = [], {**words, 'quotes': []}          # all text is placed, nothing left for the end
        else:
            # Nobody has arranged this event: the collage sits before the last photo, so it ends on its last shot.
            N, L = len(solos), len(lines)
            if collage:
                before = N - 1 if layout[-1] == 'solo' and N > 1 else N      # how many solos come before the collage
            else:
                before = N
            cap = lambda n: lines[n * L // N] if narrated else None
            blocks, flow = [], []

            def solo_block(n, i):
                if narrated:       # a line shows once, under the first photo that carries it
                    same = n > 0 and n * L // N == (n - 1) * L // N
                    text = [] if same else [lines[n * L // N]]
                else:
                    text = [l for j, l in enumerate(lines) if j * N // L == n] if L else []
                return {'type': 'solo', 'media': items[i], 'lines': text}

            if narrated and before:
                blocks.append({'type': 'scene', 'steps': [{'media': items[i], 'cap': cap(n)} for n, i in enumerate(solos[:before])]})
            else:
                blocks += [solo_block(n, i) for n, i in enumerate(solos[:before])]
            if collage:
                order = [hero] + [j for j in collage if j != hero]
                blocks.append({'type': 'collage', 'hero': True, 'bento': len(order) > 6, 'items': [items[j] for j in order]})
            blocks += [solo_block(before + n, i) for n, i in enumerate(solos[before:])]
            if solos: lines = []                       # the text now sits with the photos

        days = [D.date.fromisoformat(when(x['file'])[:10]) for x in chosen if when(x['file']) and not c.get('last')]
        if not days and not c.get('last'): days = [D.date.fromisoformat(f['when'][:10]) for f in e['items'] if f['when']]
        if not days and c.get('from'): days = [D.date.fromisoformat(str(c['from']))]
        trip_id, header = e.get('trip') or c.get('trip'), None
        if trip_id and trip_id != last_trip and trip_id not in headed:
            t = (p.cfg.get('trips') or {}).get(trip_id, {})
            header = {'title': t.get('heading') or t.get('title', trip_id), 'dates': t.get('dates', '')}
        last_trip = trip_id; headed.add(trip_id)

        renamed = (picks.get('title_edits') or {}).get(eid)     # a name typed in the picker beats the postcard label
        title = renamed or words.get('title') or e['title']
        kind = 'aside' if c.get('aside') else 'finale' if c.get('finale') else 'between' if eid.startswith('everyday-') else 'event'
        s = {'id': eid, 'type': kind, 'title': renamed or c.get('aside') or title, 'date': date_label(days),
             'month': f'{min(days):%B}' if days else '', 'blocks': blocks, 'lines': lines,
             'quotes': words.get('quotes', []), 'trip': header}
        if not final: s['picker'] = f'../../picker.html#ev-{eid}'
        if c.get('closing') and common.source(p, c['closing']):
            s['closing'] = media.still(c['closing']); s['closing']['when'] = when(c['closing'])
        sections.append(s)

    captions = site_cfg.get('reel_captions') or {}
    stars = sorted((x for k, v in by.items() if k not in hidden for x in v if x.get('star')), key=lambda x: when(x['file']) or '')
    reel = []
    for x in stars:
        m = media.still(x['file'], 1100); m['when'] = when(x['file']); m['caption'] = captions.get(x['file']); reel.append(m)

    year = p.cfg['year']
    site = {'title': site_cfg.get('title') or p.cfg.get('project_title') or str(year), 'year': year, 'draft': not final,
            'subtitle': site_cfg.get('subtitle', 'A year in photos'), 'lede': site_cfg.get('lede', ''),
            'ending': site_cfg.get('ending', ''), 'credit': site_cfg.get('credit', ''),
            'reel': reel, 'sections': sections, 'skipped': skipped}
    assets = Path(__file__).with_name('assets')
    if not portable:
        common.write_text(out / '_worker.js', (assets / '_worker.js').read_text(encoding='utf-8'))
        common.write_text(out / 'story.json', json.dumps(site, indent=1))
    template = (assets / 'site_template.html').read_text(encoding='utf-8')
    if portable:
        template = re.sub(r'<link[^>]+fonts\.(?:googleapis|gstatic)\.com[^>]*>', '', template)
    css = theme if theme is not None else read_theme(p.dir / 'design.css')
    data = _portable(site) if portable else site
    html = template.replace('/*STORY*/null', json.dumps(data).replace('<', '\\u003c'))
    if css:
        html = html.replace('</head>', f'<style>\n{css}\n</style>\n</head>', 1)
    if not final and (assets / 'preview_controls.html').exists():
        controls = (assets / 'preview_controls.html').read_text(encoding='utf-8')
        html = re.sub(r'<body[^>]*>', lambda match: match[0] + controls, html, count=1)
    common.write_text(out / 'index.html', html)
    media.prune()
    site['sources'] = sorted(media.sources)
    return site


def read_theme(path):
    path = Path(path)
    if not path.exists():
        return ''
    css = path.read_text(encoding='utf-8')
    if len(css) > 64_000 or '<' in css or re.search(r'@import|url\s*\(', css, flags=re.I):
        raise ValueError('Designs must be local CSS under 64 KB, without imports, URLs or HTML.')
    return css

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--final']
    r = run(args[0] if args else '.', '--final' in sys.argv)
    print(len(r['sections']), 'events,', len(r['reel']), 'in the reel,', len(r['sources']), 'files used')
    for k in r['skipped']: print('  skipped (file not found):', k)
