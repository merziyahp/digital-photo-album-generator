import subprocess
import pytest, yaml
from PIL import Image, ImageDraw

def photo(path, seed, size=(3200, 2400)):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new('RGB', size, ((seed * 53) % 255, (seed * 97) % 255, (seed * 31) % 255))
    d = ImageDraw.Draw(im)
    for i in range(12):
        x, y = (seed * 371 + i * 613) % size[0], (seed * 733 + i * 419) % size[1]
        d.rectangle([x, y, x + 500, y + 300], fill=((i * 41 + seed * 7) % 255, (i * 17) % 255, (seed * 11 + i * 23) % 255))
    im.save(path, quality=80)

@pytest.fixture
def project(tmp_path):
    """A tiny real project: three photos and a video in a photo folder, plus an events.yaml."""
    root, proj = tmp_path / 'photos', tmp_path / 'proj'
    photo(root / 'Snow' / '20260125_120000.jpg', 1)
    photo(root / 'Snow' / '20260126_130000.jpg', 2)
    photo(root / 'Zoo' / '20260331_100000.jpg', 3)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=duration=8:size=640x360:rate=12',
                    '-pix_fmt', 'yuv420p', str(root / 'Zoo' / '20260331_110000.mp4')], check=True)
    proj.mkdir()
    (proj / 'events.yaml').write_text(yaml.safe_dump({
        'project': 'test-2026', 'project_title': 'Test', 'year': 2026, 'photo_root': str(root), 'editor_layout': 'classic',
        'exclude': [], 'reassign': {},
        'events': [{'id': 'snow', 'title': 'Snow', 'from': '2026-01-25', 'to': '2026-01-26'},
                   {'id': 'zoo', 'title': 'Zoo', 'from': '2026-03-31'},
                   {'id': 'empty', 'title': 'Nothing yet', 'from': '2026-05-01'}]}, sort_keys=False))
    (proj / 'story.md').write_text('## Snow\n<!-- snow · 2026-01-25 · 2 files -->\n\nSnow came.\n\n## Zoo\n<!-- zoo · 2026-03-31 · 2 files -->\n\nA day at the zoo.\n\n> mom: Hello\n')
    return proj, root
