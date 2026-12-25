"""Optional: build the finished site and upload it to the project's Cloudflare Pages project.
Set in events.yaml:  site: {publish: {cloudflare: my-project-name}}. Usage: publish.py <project>"""
import sys, re, shutil, subprocess
from pathlib import Path
from . import common, build_site

LOGIN = 'Log in to Cloudflare once: run  npx wrangler login  in Terminal, then click Publish again.'

def target(p):
    """The Cloudflare Pages project name, or None when publishing is not set up."""
    name = (((p.cfg.get('site') or {}).get('publish')) or {}).get('cloudflare')
    return str(name) if name and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,57}', str(name)) else None

def run(project):
    p = common.load(project)
    name = target(p)
    if not name: raise ValueError('Publishing is not set up: add site: {publish: {cloudflare: your-project-name}} to events.yaml.')
    npx = shutil.which('npx')
    if not npx: raise ValueError('Publishing needs Node.js (nodejs.org).')
    site = build_site.run(project, final=True)
    if site['skipped']: raise ValueError('Not published. These picked files cannot be found: ' + ', '.join(site['skipped']))
    r = subprocess.run([npx, '--yes', 'wrangler', 'pages', 'deploy', '_site/story', '--project-name', name, '--branch', 'main', '--commit-dirty=true'],
                       cwd=p.dir, capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
    out = re.sub(r'\x1b\[[0-9;]*m', '', r.stdout + r.stderr)
    if r.returncode:
        if re.search(r'CLOUDFLARE_API_TOKEN|not logged in|wrangler login|Authentication error', out, re.I): raise ValueError(LOGIN)
        raise ValueError('Cloudflare did not accept the upload: ' + ' '.join(out.split())[-400:])
    return {'url': f'https://{name}.pages.dev/', 'events': len(site['sections'])}

if __name__ == '__main__':
    print(run(sys.argv[1] if len(sys.argv) > 1 else '.'))
