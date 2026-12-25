"""Entrypoint for a frozen Mac app or Windows bundle."""

import os
from pathlib import Path
import sys

from photo_story.__main__ import main

root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
bundled = root / 'media-tools'
if bundled.is_dir():
    os.environ['PATH'] = str(bundled) + os.pathsep + os.environ.get('PATH', '')

main()
