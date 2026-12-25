# Photo Story

If someone asks to make or change a photo album, follow `plugins/photo-story/skills/photo-story/SKILL.md`. No plugin install is needed here. Assume they are not technical: use plain words and ask one question at a time.

## If the `photo-story` command is missing

Explain what you will install and why, and wait for a yes. You need Python 3.11 or newer and FFmpeg. Then, from this folder:

- Mac: `python3 -m venv .venv && .venv/bin/python -m pip install .`, then use `.venv/bin/photo-story`.
- Windows: `py -3 -m venv .venv; .\.venv\Scripts\python.exe -m pip install .`, then use `.\.venv\Scripts\photo-story.exe`.

If they already downloaded the app, you can use its executable instead and skip the install.

## A new album

1. Ask which folder holds their photos. Put the album project outside that folder.
2. Run `create`, then offer to start from their story (see the skill).
3. Run `open "<project>"` so they can adjust it in the browser. It keeps running until stopped, so run it in the background.
