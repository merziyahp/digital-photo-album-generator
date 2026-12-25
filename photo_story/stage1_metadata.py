"""Stage 1: inventory + metadata. No AI. Writes <project>/inventory.csv.
Incremental: a file with the same size and modified time keeps its row.
Usage: stage1_metadata.py <project>"""
import sys, os, re, csv, json, subprocess, datetime
from pathlib import Path
from PIL import Image
import exifread
from . import common

IMG = {'.jpg', '.jpeg', '.heic', '.heif', '.png', '.webp'}
VID = {'.mp4', '.mov', '.m4v'}
pat_phone = re.compile(r'^(\d{8})_(\d{6})')
pat_wa = re.compile(r'^(?:IMG|VID)-(\d{8})-WA\d+')
pat_pxl = re.compile(r'^PXL_(\d{8})_(\d{6})')
from zoneinfo import ZoneInfo
HOME_TZ = ZoneInfo(os.environ['PHOTO_HOME_TZ']) if os.environ.get('PHOTO_HOME_TZ') else None
def utc_to_local(dt): return dt.replace(tzinfo=datetime.timezone.utc).astimezone(HOME_TZ).replace(tzinfo=None)

def fn_date(name):
    m = pat_phone.match(name)
    if m: return datetime.datetime.strptime(m.group(1)+m.group(2), '%Y%m%d%H%M%S'), 'phone_pattern'
    m = pat_wa.match(name)
    if m: return datetime.datetime.strptime(m.group(1), '%Y%m%d'), 'whatsapp'
    m = pat_pxl.match(name)  # Pixel filenames are UTC
    if m: return utc_to_local(datetime.datetime.strptime(m.group(1)+m.group(2), '%Y%m%d%H%M%S')), 'pixel'
    return None, 'unknown'

def img_meta(p):
    d = {}
    with open(p, 'rb') as f:
        try:
            tags = exifread.process_file(f, details=False)
        except (ValueError, IndexError, OSError):
            tags = {}
    def g(k): v = tags.get(k); return str(v).strip() if v else ''
    d['exif_dt'] = g('EXIF DateTimeOriginal') or g('Image DateTime')
    d['make'] = g('Image Make'); d['model'] = g('Image Model')
    d['software'] = g('Image Software')
    d['gps'] = 'GPS GPSLatitude' in tags
    try:
        with Image.open(p) as im:
            d['w'], d['h'] = im.size
            if not d['exif_dt']:
                exif = im.getexif()
                d['exif_dt'] = str(exif.get_ifd(34665).get(36867) or exif.get(36867) or exif.get(306) or '')
    except Exception as e: d['w'] = d['h'] = ''
    return d

def vid_meta(p):
    d = {'make': '', 'model': '', 'software': '', 'gps': False}
    try:
        r = subprocess.run(['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', '-show_streams', p],
                           capture_output=True, text=True, timeout=60)
        j = json.loads(r.stdout)
        t = j.get('format', {}).get('tags', {})
        d['exif_dt'] = t.get('creation_time', '')
        d['gps'] = any('location' in k.lower() for k in t)
        d['duration'] = round(float(j['format'].get('duration', 0)), 1)
        vs = [s for s in j['streams'] if s.get('codec_type') == 'video']
        if vs: d['w'], d['h'] = vs[0].get('width'), vs[0].get('height')
        for k in t:
            if 'manufacturer' in k.lower() or k.lower().endswith('make'): d['make'] = t[k]
            if k.lower().endswith('model'): d['model'] = t[k]
    except Exception as e:
        d['exif_dt'] = ''
    return d

def stamp(path):
    st = os.stat(path)
    return st.st_size, datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds')

def row(root, path):
    fn, p = path.name, str(path)
    ext = os.path.splitext(fn)[1].lower()
    kind = 'photo' if ext in IMG else 'video'
    m = img_meta(p) if kind == 'photo' else vid_meta(p)
    try:
        fdt, src = fn_date(fn)
    except ValueError:
        fdt, src = None, 'unknown'
    # parse capture dt
    cdt = None
    s = m.get('exif_dt', '')
    for fmt in ('%Y:%m:%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S.%fZ', '%Y-%m-%dT%H:%M:%SZ'):
        try: cdt = datetime.datetime.strptime(s, fmt); break
        except: pass
    if kind == 'photo' and cdt: when, wsrc = cdt, 'exif'
    elif fdt: when, wsrc = fdt, 'filename'
    elif cdt: when, wsrc = utc_to_local(cdt), 'video_utc'
    else: when, wsrc = None, 'none'
    st = os.stat(p)
    return dict(folder=path.parent.relative_to(root).as_posix(), file=fn, kind=kind, bytes=st.st_size,
        src_guess=src, fn_dt=fdt.isoformat() if fdt else '', capture_dt=cdt.isoformat() if cdt else '',
        make=m.get('make',''), model=m.get('model',''), software=m.get('software',''),
        gps=m.get('gps', False), w=m.get('w',''), h=m.get('h',''), duration=m.get('duration',''),
        when=when.isoformat() if when else '', when_src=wsrc, mtime=datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds'))

def media_files(root):
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(x for x in dns if not x.startswith(('_', '.')) and not (Path(dp) / x).is_symlink())
        for fn in sorted(fns):
            path = Path(dp) / fn
            if not fn.startswith('.') and path.suffix.lower() in IMG | VID and not path.is_symlink() and path.is_file():
                yield path

def scan(root, previous=()):
    old = {common.key(r): r for r in previous}
    rows = []
    for path in media_files(root):
        r = old.get(path.relative_to(root).as_posix())
        size, mtime = stamp(path)
        rows.append(r if r and int(r['bytes']) == size and r['mtime'] == mtime else row(root, path))
    return rows

if __name__ == '__main__':
    p = common.load(sys.argv[1] if len(sys.argv) > 1 else '.')
    rows = scan(p.root, common.read_csv(p.dir / 'inventory.csv'))
    common.write_csv(p.dir / 'inventory.csv', rows)
    print(len(rows), 'files')
