"""Finalize a project: build the site without draft links, then keep copies of the files the site uses.
  full     byte-for-byte originals in <project>/originals/
  archive  photos resized to 2400px, videos re-encoded to fit 2400px
  none     no copies; the built site only
Never changes the photo folder. Usage: finalize.py <project> full|archive|none"""
import sys, json, shutil, subprocess, datetime, os
from PIL import Image, ImageOps
from . import common, build_site

LEVELS = ('full', 'archive', 'none')

def archive(src, dst):
    tmp = dst.with_name('tmp-' + dst.name)
    if src.suffix.lower() in ('.mp4', '.mov', '.m4v'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-map_metadata', '0',
                        '-vf', "scale='min(2400,iw)':'min(2400,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', str(tmp)], check=True)
    else:
        im = Image.open(src); exif = im.getexif(); im = ImageOps.exif_transpose(im)
        exif.pop(0x0112, None)                                  # already rotated
        if im.mode != 'RGB' and src.suffix.lower() != '.png': im = im.convert('RGB')
        im.thumbnail((2400, 2400)); im.save(tmp, quality=90, exif=exif.tobytes())
    os.replace(tmp, dst)

def run(project, level):
    level = level.lower()
    if level not in LEVELS: sys.exit('level must be full, archive or none')
    p = common.load(project)
    site = build_site.run(p.dir, final=True)
    if site['skipped']:
        build_site.run(p.dir)
        sys.exit('Not finalized. These picked files cannot be found:\n  ' + '\n  '.join(site['skipped']))
    if level != 'none':
        for k in site['sources']:
            src, dst = common.source(p, k), p.dir / 'originals' / k
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src == dst: continue                             # the photo folder is gone; this copy is all there is
            if level == 'full': shutil.copy2(src, dst)
            else: archive(src, dst)
    done = {'level': level, 'at': datetime.datetime.now().isoformat(timespec='seconds'), 'files': site['sources']}
    (p.dir / 'finalized.json').write_text(json.dumps(done, indent=1))
    return done

if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    r = run(sys.argv[1], sys.argv[2])
    print('finalized:', r['level'], '·', len(r['files']), 'files')
