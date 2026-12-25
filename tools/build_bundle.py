"""Freeze Photo Story on the target OS with a supplied FFmpeg distribution."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--media-bin', type=Path, required=True,
                        help='Directory containing platform-native ffmpeg and ffprobe executables')
    parser.add_argument('--dist', type=Path, default=Path('dist'))
    parser.add_argument('--work', type=Path, default=Path('build'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    extension = '.exe' if os.name == 'nt' else ''
    binaries = [args.media_bin.resolve() / (name + extension) for name in ('ffmpeg', 'ffprobe')]
    for binary in binaries:
        if not binary.is_file():
            parser.error(f'Missing {binary.name} in --media-bin.')
    try:
        encoders = subprocess.check_output([str(binaries[0]), '-hide_banner', '-encoders'], text=True)
    except (OSError, subprocess.CalledProcessError) as error:
        parser.error(f'FFmpeg could not run on this platform: {error}')
    if 'libx264' not in encoders or 'aac' not in encoders:
        parser.error('The current renderer requires FFmpeg with libx264 and AAC.')
    dist, work = args.dist.resolve(), args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-m', 'PyInstaller', '--name', 'Photo Story', '--onedir',
               '--distpath', str(dist), '--workpath', str(work), '--specpath', str(work),
               '--paths', str(root), '--collect-data', 'photo_story', '--collect-all', 'pillow_heif',
               '--osx-bundle-identifier', 'local.photostory.album']
    command.extend(['--console', '--hide-console', 'hide-early'] if os.name == 'nt' else ['--windowed'])
    for binary in binaries:
        command.extend(['--add-binary', f'{binary}:media-tools'])
    for source, destination in (
        ('.agents/plugins/marketplace.json', 'ai-setup/.agents/plugins'),
        ('.claude-plugin/marketplace.json', 'ai-setup/.claude-plugin'),
        ('plugins/photo-story', 'ai-setup/plugins/photo-story'),
    ):
        command.extend(['--add-data', f'{root / source}:{destination}'])
    command.append(str(root / 'tools' / 'desktop_entry.py'))
    environment = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / 'cache'))
    subprocess.run(command, cwd=root, env=environment, check=True)
    print(f'Bundle created in {dist}. Test it without the source runtime before distributing.')


if __name__ == '__main__':
    main()
