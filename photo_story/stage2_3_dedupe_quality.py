"""Stage 2: exact duplicates (sha256). Stage 3: near-duplicates (perceptual hash on downscaled
previews, compared within a time window or across folders) + blur/exposure scores.
Videos: a middle keyframe is hashed so a video and its still / its WhatsApp copy can match.
Incremental: rows already in inventory_scored.csv with the same size and modified time are not re-read.
Usage: stage2_3_dedupe_quality.py <project>"""
import sys, os, csv, hashlib, subprocess, tempfile, datetime as D
from PIL import Image, ImageOps
import imagehash, cv2, numpy as np
from . import common

SCORED = ('sha', 'phash', 'dhash', 'sharp', 'bright', 'clip_dark', 'clip_bright')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def preview(root, tmp, x):
    p = os.path.join(root, x['folder'], x['file'])
    if x['kind'] == 'video':
        dur = float(x['duration'] or 1)
        fp = os.path.join(tmp, x['file'] + '.jpg')
        for ss in (str(dur / 2), '0'):
            subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-ss', ss, '-i', p, '-frames:v', '1',
                            '-vf', 'scale=640:-1', fp], timeout=60)
            if os.path.exists(fp): break
        im = Image.open(fp)
    else:
        im = Image.open(p); im.draft('RGB', (800, 800)); im = ImageOps.exif_transpose(im)
    im = im.convert('RGB'); im.thumbnail((640, 640)); return im

def score(root, tmp, x):
    p = os.path.join(root, x['folder'], x['file'])
    x['sha'] = sha(p)
    try:
        im = preview(root, tmp, x)
        x['phash'] = str(imagehash.phash(im)); x['dhash'] = str(imagehash.dhash(im))
        g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
        x['sharp'] = round(cv2.Laplacian(g, cv2.CV_64F).var(), 1)
        x['bright'] = round(float(g.mean()), 1)
        x['clip_dark'] = round(float((g < 10).mean()), 3); x['clip_bright'] = round(float((g > 245).mean()), 3)
    except Exception as e:
        x['phash'] = x['dhash'] = ''; x['sharp'] = x['bright'] = x['clip_dark'] = x['clip_bright'] = ''
        print('preview failed', p, e)

def run(project):
    p = common.load(project)
    root, out = str(p.root), str(p.dir)
    rows = common.read_csv(p.dir / 'inventory.csv')
    old = {common.key(r): r for r in common.read_csv(p.dir / 'inventory_scored.csv')}
    with tempfile.TemporaryDirectory() as tmp:
        for x in rows:
            o = old.get(common.key(x))
            if o and o.get('phash') and (o['bytes'], o['mtime']) == (str(x['bytes']), x['mtime']):
                x.update({k: o[k] for k in SCORED})
            else:
                score(root, tmp, x)
    # Stage 2: exact duplicates
    by = {}
    for x in rows:
        if x['sha']: by.setdefault(x['sha'], []).append(x)
    exact = [g for g in by.values() if len(g) > 1]

    # Stage 3: near duplicates (union-find)
    par = list(range(len(rows)))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    hashes = [(i, int(x['phash'], 16), int(x['dhash'], 16)) for i, x in enumerate(rows) if x['phash'] and x['dhash']]
    bit_count = getattr(int, 'bit_count', lambda value: bin(value).count('1'))
    for index, (i, a, b) in enumerate(hashes):
        for offset in range(index + 1, len(hashes)):
            j, c, d = hashes[offset]
            if bit_count(a ^ c) <= 10 and bit_count(b ^ d) <= 12:
                par[f(i)] = f(j)
    groups = {}
    for i in range(len(rows)): groups.setdefault(f(i), []).append(i)
    near = [g for g in groups.values() if len(g) > 1]

    def qscore(x):  # higher = better keeper: resolution, sharpness, not a WhatsApp copy
        px = int(x['w'] or 0) * int(x['h'] or 0)
        return (x['src_guess'] != 'whatsapp', px, float(x['sharp'] or 0))

    with common.atomic_output(os.path.join(out, 'near_duplicates.csv'), newline='') as fo:
        w = csv.writer(fo); w.writerow(['group', 'role', 'folder', 'file', 'kind', 'when', 'w', 'h', 'sharp', 'bytes'])
        for gi, g in enumerate(sorted(near, key=lambda g: rows[g[0]]['when'])):
            g = sorted(g, key=lambda i: qscore(rows[i]), reverse=True)
            for k, i in enumerate(g):
                x = rows[i]; w.writerow([gi, 'keep' if k == 0 else 'drop?', x['folder'], x['file'], x['kind'], x['when'], x['w'], x['h'], x['sharp'], x['bytes']])

    with common.atomic_output(os.path.join(out, 'exact_duplicates.csv'), newline='') as fo:
        w = csv.writer(fo); w.writerow(['sha', 'folder', 'file'])
        for g in exact:
            for x in g: w.writerow([x['sha'][:12], x['folder'], x['file']])

    fields = [k for k in rows[0] if k not in SCORED] + list(SCORED)
    common.write_csv(os.path.join(out, 'inventory_scored.csv'), rows, fields)
    print('exact groups', len(exact), 'files', sum(len(g) for g in exact))
    print('near groups', len(near), 'files', sum(len(g) for g in near))

if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '.')
