---
name: photo-story
description: Turn an authorized local photo folder into a Photo Story album, refine chapters or picks, or preview a new album design.
---

# Photo Story

Use a local session. Run `photo-story --help` to check the installed app before trying to process photos. If the command is unavailable, ask for the desktop executable path or help the user install the runtime from the Photo Story repository. This skill does not install dependencies automatically.

## Make a draft

1. Ask for or confirm the source photo folder and project destination. Choose a project folder outside the originals. Run `photo-story create "<source>" "<project>"`. To revisit a project, use its existing folder instead of creating it again.
2. Run `photo-story summary "<project>"`. Show a short chapter timeline and ask about highlights the family wants to include if they have not already supplied them. Keep unknown dates and uncertain names visible. Never infer people's names or invent captions as facts.
3. For a visual review, ask the user before passing any photos or thumbnails to the model provider. On approval, run `photo-story review-sheet "<project>" "<chapter-id>" "<output.jpg>"` for the small set of chapters that needs review. Read the numbered local map next to the contact sheet as needed. Keep the originals local.
4. Propose changes and show the user what will change. Use `picks.json` as the source for the existing decisions. To apply an approved selection or move proposal, write a separate JSON copy with the same structure, preserving unrelated chapters, and run `photo-story apply-picks "<project>" "<proposed-picks.json>"`. For a chapter rename, use the existing event ID in `title_edits`. Never modify image files.
5. Open the draft with `photo-story open "<project>"` or let the user choose **Open existing album** in the standalone launcher. Anything they approve in the editor takes precedence over later suggestions.

## Start from their story

Use when they want a highlights draft, ideally before any editing, because it replaces chapters and picks. Ask them to describe their year. Run `photo-story timeline "<project>"` (add `--day YYYY-MM-DD` to list a day) and match the story to dates. Ask about anything uncertain. Show the chapter list and wait for approval. Write `{"chapters":[{"title":"","from":"YYYY-MM-DD","to":"YYYY-MM-DD","files":[],"note":""}]}` and run `photo-story apply-story "<project>" "<plan.json>"`. Use `note` only for their own words. With permission, improve the picks using `review-sheet` and `apply-picks`. The previous chapters and picks are saved in the project's `story_history` folder.

## Change a design

Ask what to take from a reference: colors, typography, cover treatment, photo sizes, chapter spacing, or collage density. Existing selections, captions, and chapter order are part of the content, and should stay intact.

Write a project-local CSS proposal outside `design.css`. You can customize the printed album’s `--paper`, `--print`, `--ink`, `--accent`, `--hand`, and `--read` tokens, cover `#open`, chapter `.event-block`, and poster `.card` styles. Use local or system fonts. External imports, external URLs, HTML, and custom scripts are outside this workflow. Run `photo-story preview-design "<project>" "<proposal.css>"`. Show the preview, the opening, and a representative chapter at desktop and phone widths as available. To accept it, use **Change design → Apply proposed design** or run `photo-story apply-design "<project>"` after approval. `photo-story restore-design "<project>"` restores the previous look.

Share through the app or `photo-story export "<project>" "<album.zip>"`. Hosting is a separate user choice described in the README. Do not publish an album for the user.
