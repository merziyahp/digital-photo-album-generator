// Asks for a password once, then remembers the visitor with a cookie. Runs on Cloudflare Pages.
// Set PASSWORD in the project's Settings > Variables and secrets, then deploy again. With none set, nobody gets in.
const DAYS = 90;

async function token(password) {      // what the cookie holds: not the password, and useless once it changes
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('family-album:' + password));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('');
}

function page(message) {
  return new Response(`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Family album</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#141413;color:#efeae2;font:17px/1.5 -apple-system,sans-serif}
form{display:grid;gap:12px;padding:24px;width:min(320px,100vw - 48px)}input,button{font:inherit;padding:11px;border-radius:8px;border:1px solid #3a3733}button{background:#e8b04a;border-color:#e8b04a}</style>
<form method="post"><label for="p">${message}</label><input id="p" name="password" type="password" autocomplete="current-password" autocapitalize="off" required autofocus><button>Open</button></form>`,
    {status: 401, headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'}});
}

export default {
  async fetch(request, env) {
    const password = (env.PASSWORD || '').trim();      // a pasted space or new line should not lock people out
    if (!password) return page('This album is locked: no PASSWORD is set for this deployment.');
    const pass = await token(password);
    if ((request.headers.get('Cookie') || '').split(/;\s*/).includes('album=' + pass)) return env.ASSETS.fetch(request);
    if (request.method !== 'POST') return page('This album is private. Password:');
    let given = '';
    try { given = String((await request.formData()).get('password') || '').trim(); } catch (e) {}
    if (given !== password) return page('That password did not work. Try again:');
    const url = new URL(request.url);
    return new Response(null, {status: 303, headers: {Location: url.pathname + url.search,
      'Set-Cookie': `album=${pass}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax`}});
  }
};
