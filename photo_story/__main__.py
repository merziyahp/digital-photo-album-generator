"""Standalone launcher and commands shared by the Claude Code and Codex plugins."""

import argparse
import json
from pathlib import Path
import sys
from threading import Thread
import webbrowser

from . import common, finalize, project, review, serve, sharing, story_draft


def album_from_folder(source, progress=print):
    folder = project.new_location(source)
    if (folder / 'events.yaml').is_file():
        return folder
    return project.create(source, folder, progress=progress)


def open_dialog():
    if sys.platform == 'darwin' and sys.version_info >= (3, 10):
        from . import mac_launcher
        return mac_launcher.open_dialog(album_from_folder)
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except ImportError as error:
        raise ValueError('Use photo-story open <photo folder> when Tk is unavailable.') from error

    window = tk.Tk()
    window.title('Photo Story')
    window.minsize(420, 220)
    frame = ttk.Frame(window, padding=26)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Photo Story', font=('TkDefaultFont', 19, 'bold')).pack(anchor='w')
    status = tk.StringVar(value='Choose your photos to make an album.')
    ttk.Label(frame, textvariable=status, wraplength=380).pack(anchor='w', pady=(8, 15))
    server = None

    def progress(message):
        status.set(message)
        window.update_idletasks()

    def open_album(new):
        nonlocal server
        selected = filedialog.askdirectory(title='Choose photo folder' if new else 'Choose album project folder')
        if not selected: return
        for control in controls: control.configure(state='disabled')
        window.protocol('WM_DELETE_WINDOW', lambda: None)
        try:
            active = album_from_folder(selected, progress) if new else common.load(selected).dir
            progress('Opening your draft…')
            project.prepare(active)
            server = serve.make_server(active, 0, draft_first=True)
        except (OSError, ValueError, RuntimeError, SystemExit) as error:
            messagebox.showerror('Photo Story', str(error), parent=window)
            status.set('Choose another folder or try again.')
            for control in controls: control.configure(state='normal')
            window.protocol('WM_DELETE_WINDOW', window.destroy)
        else:
            Thread(target=server.serve_forever, daemon=True).start()
            address = f'http://127.0.0.1:{server.server_port}/'
            for control in controls: control.destroy()
            status.set('Your album is open in your browser. Keep this window open while you work.')
            ttk.Button(frame, text='Return to album', command=lambda: webbrowser.open(address)).pack(anchor='w')
            ttk.Button(frame, text='Quit Photo Story', command=window.destroy).pack(anchor='w', pady=(8, 0))
            window.protocol('WM_DELETE_WINDOW', window.destroy)
            webbrowser.open(address)

    controls = [ttk.Button(frame, text='Choose photo folder', command=lambda: open_album(True)),
                ttk.Button(frame, text='Open existing album', command=lambda: open_album(False))]
    for control in controls: control.pack(anchor='w', pady=4)
    window.mainloop()
    if server is not None:
        server.shutdown()
        server.server_close()


def resolve_project(value):
    path = Path(value).expanduser()
    if not path.exists() and len(path.parts) == 1:
        candidate = Path.cwd() / 'projects' / path
        if candidate.is_dir(): return candidate
    return path


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command')
    create = commands.add_parser('create', help='Create an album project from a photo folder')
    create.add_argument('source')
    create.add_argument('project')
    create.add_argument('--title')
    opener = commands.add_parser('open', help='Open an existing project or a folder of originals')
    opener.add_argument('folder')
    opener.add_argument('--no-browser', action='store_true')
    for name in ('serve', 'scan', 'rescan', 'build', 'export', 'finalize', 'preview-design',
                 'apply-design', 'restore-design', 'summary', 'review-sheet', 'apply-picks', 'timeline', 'apply-story'):
        command = commands.add_parser(name)
        command.add_argument('project')
        if name == 'serve': command.add_argument('port', nargs='?', default=8626, type=int)
        if name == 'export':
            command.add_argument('destination')
            command.add_argument('--allow-missing', action='store_true')
        if name == 'finalize': command.add_argument('level', choices=['full', 'archive', 'none'])
        if name == 'preview-design': command.add_argument('css')
        if name == 'apply-picks': command.add_argument('picks_file', type=Path)
        if name == 'timeline': command.add_argument('--day')
        if name == 'apply-story': command.add_argument('plan', type=Path)
        if name == 'review-sheet':
            command.add_argument('chapter')
            command.add_argument('output', type=Path)
    options = parser.parse_args(args)
    try:
        if not options.command:
            open_dialog()
            return
        if options.command == 'open':
            item = Path(options.folder).expanduser()
            folder = item if (item / 'events.yaml').is_file() else album_from_folder(item)
            serve.main(folder, 0, open_browser=not options.no_browser)
            return
        folder = resolve_project(options.project)
        if options.command == 'create':
            print(project.create(options.source, folder, options.title, print))
        elif options.command == 'serve':
            serve.main(folder, options.port)
        elif options.command in ('scan', 'rescan'):
            print(json.dumps(project.scan(folder), indent=2))
        elif options.command == 'build':
            print(len(project.prepare(folder)['sections']), 'chapters')
        elif options.command == 'export':
            print(sharing.export(folder, options.destination, allow_missing=options.allow_missing))
        elif options.command == 'finalize':
            print(finalize.run(folder, options.level)['level'])
        elif options.command == 'preview-design':
            print(sharing.preview(folder, options.css))
        elif options.command in ('apply-design', 'restore-design'):
            print(sharing.apply_design(folder, restore=options.command == 'restore-design'))
        elif options.command == 'timeline':
            print(json.dumps(story_draft.timeline(folder, options.day)))
        elif options.command == 'apply-story':
            plan = project.read_json(options.plan, None)
            print(json.dumps(story_draft.apply(folder, plan)))
        elif options.command == 'summary':
            p = common.load(folder)
            data = project.read_json(p.dir / 'candidates.json', {})
            if not data:
                raise ValueError('Build a draft before asking for a summary.')
            print(json.dumps({'title': data['project_title'], 'year': data['year'], 'chapters': [
                {'id': e['id'], 'title': e['title'], 'media': e['files'],
                 'first_date': min((item['when'][:10] for item in e['items'] if item['when']), default=None)}
                for e in data['events']]}, ensure_ascii=False, indent=2))
        elif options.command == 'review-sheet':
            print(json.dumps(review.sheet(folder, options.chapter, options.output)))
        elif options.command == 'apply-picks':
            data = project.read_json(options.picks_file, None)
            if not isinstance(data, dict):
                raise ValueError('Choose a valid picks JSON file.')
            if 'saved' in data:
                from datetime import datetime
                data['base_saved'] = data['saved']
                data['saved'] = datetime.now().astimezone().isoformat()
            print(json.dumps(project.save(folder, data)))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f'Photo Story: {error}\n')


if __name__ == '__main__':
    main()
