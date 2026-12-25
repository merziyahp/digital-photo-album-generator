"""The project as a small local app: the picker saves straight into the project, the site rebuilds on save,
and Rescan and Finalize work. Listens on this computer only. Usage: serve.py <project> [port]"""
import sys, json, re, datetime, mimetypes, webbrowser
import os
import subprocess
from shlex import quote
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, unquote
from . import common, finalize, project as session, sharing, stage1_metadata

def shell_arg(value):
    if sys.platform == 'win32':
        return "'" + str(value).replace("'", "''") + "'"
    return quote(str(value))


def app_command():
    """How an assistant on this computer can run this copy of Photo Story."""
    run = shell_arg(sys.executable)
    if sys.platform == 'win32':
        run = '& ' + run
    return run if getattr(sys, 'frozen', False) else run + ' -m photo_story'


def plugin_setup():
    """Return setup details for the marketplace shipped with this copy of Photo Story."""
    if getattr(sys, 'frozen', False):
        roots = (Path(sys._MEIPASS) / 'ai-setup',)
    else:
        roots = (Path(__file__).resolve().parents[1], Path.cwd())
    for root in roots:
        if not all((root / name).is_file() for name in (
            '.agents/plugins/marketplace.json',
            '.claude-plugin/marketplace.json',
            'plugins/photo-story/plugin.json',
        )):
            continue
        source = shell_arg(root)
        instructions = root / 'plugins/photo-story/skills/photo-story/SKILL.md'
        return {
            'folder': str(root),
            'instructions': str(instructions) if instructions.is_file() else None,
            'terminal': 'PowerShell' if sys.platform == 'win32' else 'Terminal',
            'codex': f'codex plugin marketplace add {source}',
            'claude': f'claude plugin install photo-story --marketplace {source}',
        }
    return None

def show_album_folder(folder):
    """Open the active project's directory in the local file manager."""
    try:
        if sys.platform == 'win32':
            os.startfile(str(folder))
        else:
            opener = '/usr/bin/open' if sys.platform == 'darwin' else 'xdg-open'
            subprocess.run([opener, str(folder)], check=True, timeout=8,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f'Open this path in your file browser: {folder}') from error


def handler(project, draft_first=False):
    p = common.load(project)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def local(self):          # refuse other hostnames pointed at this machine
            return (self.headers.get('Host') or '').split(':')[0] in ('127.0.0.1', 'localhost')

        def reply(self, code, body, kind='application/json'):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(data)

        def do_GET(self):
            if not self.local(): return self.reply(403, {'error': 'local only'})
            path = unquote(urlsplit(self.path).path)
            if path == '/':
                location = '/_site/story/index.html' if draft_first else '/picker.html'
                self.send_response(302); self.send_header('Location', location); return self.end_headers()
            if path != '/picker.html' and not path.startswith(('/photos/', '/previews/', '/_site/', '/exports/')):
                return self.reply(404, {'error': 'not found'})
            base, rel = (p.root, path[8:]) if path.startswith('/photos/') else (p.dir, path[1:])
            if '..' in Path(rel).parts or Path(rel).is_absolute():
                return self.reply(404, {'error': 'not found'})
            f = (base / rel).resolve()
            if path.startswith('/photos/'):
                if f.suffix.lower() not in (stage1_metadata.IMG | stage1_metadata.VID):
                    return self.reply(404, {'error': 'not found'})
                if not f.is_file(): base, f = p.dir / 'originals', (p.dir / 'originals' / rel).resolve()
            if path.startswith('/exports/') and f.suffix != '.zip':
                return self.reply(404, {'error': 'not found'})
            if not f.is_relative_to(base.resolve()) or not f.is_file(): return self.reply(404, {'error': 'not found'})
            size, start, end = f.stat().st_size, 0, f.stat().st_size - 1
            m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')     # so video can seek
            if m and (m[1] or m[2]):
                if m[1]: start, end = int(m[1]), min(int(m[2] or end), end)
                else: start = max(0, size - int(m[2]))
            self.send_response(206 if m else 200)
            self.send_header('Content-Type', mimetypes.guess_type(f.name)[0] or 'application/octet-stream')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            if path.startswith('/exports/'):
                self.send_header('Content-Disposition', f'attachment; filename="{f.name}"')
            self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(max(0, end - start + 1)))
            if m: self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.send_header('Cache-Control', 'no-cache'); self.end_headers()
            try:
                with open(f, 'rb') as src:
                    src.seek(start); left = end - start + 1
                    while left > 0:
                        chunk = src.read(min(left, 1 << 16))
                        if not chunk: break
                        self.wfile.write(chunk); left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError): pass

        def do_POST(self):
            # the custom header cannot be sent by another website without this server's permission
            if not self.local() or self.headers.get('X-Photo-Story') != '1': return self.reply(403, {'error': 'refused'})
            try:
                length = int(self.headers.get('Content-Length') or 0)
                if not 0 <= length <= 5_000_000:
                    return self.reply(413, {'error': 'That edit request is too large.'})
                body = json.loads(self.rfile.read(length) or b'{}')
                if not isinstance(body, dict): raise ValueError('Invalid editor request.')
                if self.path == '/api/show-album-folder':
                    show_album_folder(p.dir)
                    return self.reply(200, {'opened': True})
                with session.LOCK:
                    if self.path == '/api/save': out = session.save(p.dir, body)
                    elif self.path == '/api/rescan': out = session.scan(p.dir)
                    elif self.path == '/api/design':
                        out = {
                            'project': str(p.dir),
                            'command': app_command(),
                            'setup': plugin_setup(),
                            'preview': (p.dir / '_site/design-preview/index.html').is_file(),
                            'restore': (p.dir / 'design-previous.css').is_file(),
                        }
                    elif self.path == '/api/design/apply':
                        sharing.apply_design(p.dir, restore=body.get('restore') is True)
                        out = {'applied': True}
                    elif self.path == '/api/export':
                        slug = session.slug(p.cfg.get('project_title') or 'album')
                        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
                        file = sharing.export(p.dir, p.dir / 'exports' / f'{slug}-{stamp}.zip',
                                              allow_missing=body.get('allow_missing') is True)
                        out = {'download': '/exports/' + file.name, 'size': file.stat().st_size}
                    elif self.path == '/api/finalize':
                        r = finalize.run(p.dir, body.get('level', '')); out = {'level': r['level'], 'files': len(r['files'])}
                    else: return self.reply(404, {'error': 'not found'})
                self.reply(200, out)
            except sharing.MissingMedia as e:
                self.reply(409, {'missing': e.files, 'error': str(e)})
            except (Exception, SystemExit) as e:
                self.reply(400, {'error': str(e)})
    return H

def make_server(project, port=8626, draft_first=False):
    return ThreadingHTTPServer(('127.0.0.1', port), handler(project, draft_first))

def main(project, port=8626, *, open_browser=False, draft_first=True):
    session.prepare(project)
    with make_server(project, port, draft_first) as srv:
        url = f'http://127.0.0.1:{srv.server_port}/'
        print(f'{url}   (Ctrl+C to stop)', flush=True)
        if open_browser: webbrowser.open(url)
        try: srv.serve_forever()
        except KeyboardInterrupt: pass

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.', int(sys.argv[2]) if len(sys.argv) > 2 else 8626)
