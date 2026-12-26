# Digital Photo Album Generator AKA Photo Story
[Homepage](https://photostory.merziyah.com/)

Turn your folder of photos and videos into a beautifully styled digital album to celebrate key moments that you can share with family and friends. Digital-Photo-Album-Generator runs on your computer and keeps the originals where they are.

**Get started.** Photo Story has downloads for Mac with Apple Silicon (M1 or newer) and Windows (x64). Follow the [install guide](INSTALL.md).

**Want to leverage AI?** You can use AI to help capture your story and have the album generate chapters with descriptions and organize your photos accordingly. After your draft opens, choose **Start with my story** or **Change design** and copy the prompt into Codex or Claude Code on your computer. Use your own subscription account.

## Make an album
1. Collect all the photos and videos you want to use in a single folder
2. Open **Photo Story** and choose the photo folder. The app groups your photos using available meta data and opens a draft album.
3. Choose **Edit album** to see all identified chapters. Expand a chapter. **In album** shows what viewers will see, **All photos** lets you add more, and **Arrange** lets you set the order, captions, collages, and video or flipbook playback. To fix photos filed under the wrong chapter, go to **All photos → Move photos**. Select the batch and choose a destination chapter, or drag the group onto its heading. Photos already in the album stay included when they move.
3. Save your changes and click **Preview site** to open the album in a new tab. Choose **Share album → Download ZIP**. Send that ZIP, or unzip it and double-click **Open album.html**.

The album works offline. Recipients don’t need Photo Story. An exported album is a copy and stays the same when you edit the project.

In the picker, open **Album files → Show album folder** to find the editable project. **Album files → Archive album** offers full-size media copies, smaller archive copies, or just the finished website. The archive stays in the project folder.

**Start with your story.** On the draft, choose **Start with my story** and paste the prompt into a local Claude Code or Codex session. Dictate or type to describe your highlights, review the suggested chapters, and approve the draft when it’s ready. Do this before detailed editing because applying a story draft replaces the chapters and picks.

## Optional website hosting

Keep the ZIP on your computer or send it directly. To make a web link, extract it first and keep `index.html` and the `media/` folder together. Upload the exported album only. Your Photo Story project and originals stay local.

- **Cloudflare Pages.** In Workers & Pages, create a [Direct Upload site](https://developers.cloudflare.com/pages/get-started/direct-upload/#drag-and-drop) and drop the exported ZIP or extracted folder into it.
- **GitHub Pages.** Put `index.html` and `media/` at the root of a repository. In **Settings → Pages**, publish from that branch and its root. [GitHub Pages guide](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

These public hosting options can make the photos visible to anyone who has the link. For a family-only album, send the ZIP privately or choose a host with access controls.

## Optional AI help with Codex or Claude Code

1. Open **Start with my story** or **Change design** on the draft. For design, choose a starter such as **Travel magazine** or **Use my reference**, or describe your own idea.
2. Copy the prompt into a local Codex or Claude Code chat. It includes the current album’s location and tells your assistant how to use this copy of Photo Story. If you want the plugin available in future chats, open **Set up AI help** and choose your tool. Follow the setup steps, then use **Back to prompt** to return to your request.
3. Review the story proposal or design preview, then approve the change. Refresh the draft to see the result.

Photo Story uses your own account in Codex or Claude Code. The words you share and any file names and dates the assistant reads go to that provider. The prompt asks the assistant to get permission before looking at photo previews. The folder-to-album workflow also works without AI.

**Setting up from this repository?** Claude Code can load the plugin with `claude --plugin-dir ./plugins/photo-story` for one session. For a lasting setup, run `claude plugin install photo-story --marketplace .` from this folder. For Codex, open this repository as a local project, then install **Photo Story** from **Plugins → Photo Story Tools**. You can also register the catalog with `codex plugin marketplace add .`. [Claude Code setup](https://code.claude.com/docs/en/plugins/install#add-a-marketplace) · [Codex setup](https://developers.openai.com/plugins/build/plugins#install-a-local-plugin-manually)

## Run from source

Use Python 3.11 or newer, plus FFmpeg and ffprobe on your PATH. On Windows, include Tk when installing Python if you want the graphical folder chooser.

**Mac**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/photo-story
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\photo-story.exe
```

If Tk is unavailable, supply a folder directly, for example `photo-story open "/path/to/photos"`. Open a project folder (the one containing `events.yaml`) the same way. The app uses your local time zone for UTC-only dates by default. Set `PHOTO_HOME_TZ` to an IANA zone such as `America/New_York` when a shared library needs a specific zone.

### Build a desktop download

On each target platform, install `.[bundle]` in its Python environment and run:

```sh
python tools/build_bundle.py --media-bin "/path/to/redistributable/ffmpeg-and-ffprobe"
```

Run the build separately on macOS and Windows. Supply a platform-matched FFmpeg build with H.264 and AAC support and its redistribution notices and source information. A system FFmpeg installation is fine for source development. Test the resulting app on a machine without Python or FFmpeg installed before distributing it. Use your own signing credentials for a public download. See [FFmpeg’s redistribution guidance](https://www.ffmpeg.org/legal.html), [Apple’s notarization guide](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution), and the [Windows signing guide](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options).

### Demo and tests

The demo generates synthetic landscape illustrations. It does not read a personal photo library.

```sh
python tools/make_demo.py ./demo-output
photo-story open "./demo-output/Demo project"
python -m pip install ".[test]"
python -m playwright install chromium
python -m pytest -q
```

Share a clean source tree. Keep private project folders and album archives out of the repository.

See [release notes](RELEASE-NOTES.md) for verified behavior and the native download checklist.

## Possible extensions

I built Photo Story around the album I wanted to make. These ideas came up along the way and were left out of v0.1.0. I didn't need them for my own album, and I haven't done user research to know which would help other people most.

- **Import from Google Drive.** Let people choose one or more Drive folders as the source for an album.
- **Bring photos over from a phone.** Give people a simpler way to use photos and videos from their iPhone or Android library. Getting photos onto the desktop was one of the hardest parts of my own workflow.
- **Add voices to an album.** Let people attach a short recording to a photo or chapter. That might be a clip captured in the moment, an existing recording, or a conversation afterward about what people remember. Hearing someone's voice years later can be as meaningful as seeing the photos.

### Known UI issue

- **Improve the contrast of the Hide from site button.** The picker control should be easy to read both when a chapter is visible and when it’s hidden. Check the text against the button background in both states.

If one of these ideas would help you, [open an issue](https://github.com/merziyahp/digital-photo-album-generator/issues/new) and describe your workflow. You're also welcome to [fork the project](https://github.com/merziyahp/digital-photo-album-generator/fork) and try it yourself.

## License

Photo Story’s source code is available under the [MIT License](LICENSE). Third-party components, including the bundled FFmpeg tools, retain their own licenses.
