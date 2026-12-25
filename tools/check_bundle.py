"""Check that a built app can import and export without any system tools.

  check_bundle.py media <dir>        make sample files (needs ffmpeg and the source install)
  check_bundle.py run <dir> <app>... create and export an album using the given command
"""

from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from_media = sys.argv[1] == 'media'
work = Path(sys.argv[2]).resolve()
source = work / 'photos'

if from_media:
    from PIL import Image
    from pillow_heif import register_heif_opener

    register_heif_opener()
    source.mkdir(parents=True)
    Image.new('RGB', (1200, 800), '#48749c').save(source / '20260601_080000.jpg')
    Image.new('RGB', (1200, 800), '#9c7448').save(source / '20260601_090000.heic')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=duration=4:size=640x360:rate=12',
                    '-pix_fmt', 'yuv420p', str(source / '20260601_100000.mp4')], check=True)
else:
    app = sys.argv[3:]
    album, archive = work / 'project', work / 'album.zip'
    subprocess.run([*app, 'create', str(source), str(album)], check=True, timeout=600)
    subprocess.run([*app, 'export', str(album), str(archive)], check=True, timeout=600)
    with ZipFile(archive) as z:
        names = z.namelist()
    assert 'index.html' in names, names
    assert any(n.endswith('.mp4') for n in names), names
    assert sum(n.endswith('.jpg') for n in names) >= 2, names
    print('Smoke test passed.')
