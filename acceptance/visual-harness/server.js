// Local VISUAL harness (草測用，非驗收證據):
// - serves the REAL static assets (theme.css / workspace.css / page css+js / html templates)
// - replicates only the server's PRESENTATION wiring (inject_theme asset links +
//   auth attribute markers) so the shell CSS/JS actually mount
// - /admin/api/* returns 503 — a REAL network failure, no fabricated data;
//   pages render their genuine error/empty states
// - no login bypass of any real system: nothing here touches the real backend
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');

const STATIC_ROOT = path.join(__dirname, '..', '..', 'PROJECT', 'src', 'adapters', 'admin_web', 'static');
const PORT = process.env.HARNESS_PORT || 18999;

const ROUTES = JSON.parse(fs.readFileSync(path.join(STATIC_ROOT, 'workspace', 'routes.json'), 'utf8'));
const TEMPLATE_BY_URL = {};
for (const r of ROUTES) {
  if (!r.url || !r.template) continue;
  const tpl = String(r.template).split(',')[0].trim();
  if (!tpl.endsWith('.html')) continue;
  TEMPLATE_BY_URL[r.url.replace(/\{\*path\}.*$/, '')] = { tpl, id: r.id, title: r.title, permission: r.permission };
}

const MIME = {
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.webmanifest': 'application/manifest+json',
};

function serveFile(res, abs, status = 200) {
  fs.readFile(abs, (err, body) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('not found'); }
    res.writeHead(status, { 'Content-Type': MIME[path.extname(abs)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(body);
  });
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  const p = url.pathname;
  const theme = url.searchParams.get('harness-theme') === 'dark' ? 'dark' : 'light';
  const viewer = url.searchParams.get('harness-viewer') === '1' ? '1' : '0';

  // Real server: /admin/mock is a 307 redirect to /admin (mock.rs ADMIN_PAGE_TRI_STATE_V1).
  if (p === '/admin/mock') { res.writeHead(307, { Location: '/admin' }); return res.end(); }

  if (p.startsWith('/admin/api/') || p.startsWith('/admin/stock-api/')) {
    res.writeHead(503, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ error: 'harness_no_api' }));
  }
  // static assets — mirror the real server's route table: flat /admin/static/<name>.css
  // entries map to css/<name>.css, js/ entries map to js/<name>, everything else
  // resolves under static/ directly.
  if (p.startsWith('/admin/static/') || p.startsWith('/pub/static/')) {
    const rel = p.replace(/^\/(admin|pub)\/static\//, '').split('?')[0];
    const FLAT_CSS = new Set(['maintenance-components.css', 'account-components.css', 'mobile-timetable.css', 'mobile-navigation.css', 'dashboard.css', 'dashboard-late-fixes.css', 'dashboard-mobile.css', 'dashboard-components.css', 'dashboard-access.css', 'dashboard-extras.css', 'material-preview.css']);
    const FLAT_JS = new Set(['credits.js', 'maintenance-implementation.js', 'maintenance.js', 'dashboard-ui.js', 'app-settings.js', 'session-security.js', 'web-push.js', 'live-events.js', 'client-log.js', 'url-safety.js', 'rollcall-detect.js', 'rollcall-pending-fab.js', 'core-api.js', 'subpage-fetch.js', 'accounts.js', 'mock-rollcall.js', 'timetable.js', 'notifications-page.js']);
    let fsRel;
    if (rel.startsWith('ai/')) {
      // ai_chat.rs whitelist: opencode.css → static/opencode.css, js/opencode.js → static/js/opencode.js
      const AI_JS = ['state.js', 'api.js', 'markdown.js', 'composer.js', 'timeline.js', 'panels.js', 'command-palette.js', 'keyboard.js', 'opencode.js', 'icons.js'];
      if (rel === 'ai/opencode.css') return serveFile(res, path.join(STATIC_ROOT, 'opencode.css'));
      const m = /^ai\/js\/(.+)$/.exec(rel);
      if (m && AI_JS.includes(m[1])) return serveFile(res, path.join(STATIC_ROOT, 'js', m[1]));
      res.writeHead(404); return res.end('not found');
    }
    if (rel === 'js/dashboard-ui.js' || rel === 'dashboard-ui.js') {
      // Bundle URL: DASHBOARD_UI_JS = concat of dashboard-*.js modules (pages.rs:124)
      const parts = ['dashboard-permissions.js', 'dashboard-cookie-badge.js', 'dashboard-more-buttons.js', 'dashboard-more-links.js', 'dashboard-modal.js', 'dashboard-more-pages.js', 'dashboard-live-alerts.js', 'dashboard-header-spacious.js']
        .map(f => fs.readFileSync(path.join(STATIC_ROOT, 'js', f), 'utf8'));
      res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8', 'Cache-Control': 'no-store' });
      return res.end(parts.join('\n'));
    }
    if (rel === 'dashboard-extras.css') {
      // Bundle URL: DASHBOARD_EXTRAS_CSS = concat(dashboard-mobile, maintenance-components, dashboard-components, dashboard-access)
      const parts = ['dashboard-mobile.css', 'maintenance-components.css', 'dashboard-components.css', 'dashboard-access.css']
        .map(f => fs.readFileSync(path.join(STATIC_ROOT, 'css', f), 'utf8'));
      res.writeHead(200, { 'Content-Type': 'text/css; charset=utf-8', 'Cache-Control': 'no-store' });
      return res.end(parts.join('\n'));
    }
    if (FLAT_CSS.has(rel)) fsRel = 'css/' + rel;
    else if (FLAT_JS.has(rel) && !rel.includes('/')) fsRel = 'js/' + rel;
    else fsRel = rel;
    const abs = path.join(STATIC_ROOT, fsRel);
    if (!abs.startsWith(STATIC_ROOT)) { res.writeHead(403); return res.end(); }
    return serveFile(res, abs);
  }
  if (p === '/admin/static/theme.css') return serveFile(res, path.join(STATIC_ROOT, 'theme.css'));
  if (p === '/manifest.webmanifest') { res.writeHead(404); return res.end(); }

  // page templates
  const entry = TEMPLATE_BY_URL[p] || (p === '/admin' ? TEMPLATE_BY_URL['/admin'] : null);
  if (!entry) { return serveFile(res, path.join(STATIC_ROOT, '404.html'), 404); }
  const abs = path.join(STATIC_ROOT, entry.tpl);
  fs.readFile(abs, 'utf8', (err, html) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    let out = html;
    // auth attrs (presentation markers as pages.rs injects for an authed admin session)
    out = out.replace(/<html([^>]*)>/, (m, attrs) => `<html${attrs} data-tc6-shell="1" data-auth="ok" data-account="admin_test" data-admin="${viewer === '1' ? '0' : '1'}" data-viewer="${viewer}" data-csrf="harness-local" data-theme="${theme}" data-app-settings="1">`);
    // presentation wiring: theme + shell (mirrors inject_theme order, minimal set)
    const wiring = [
      '<script src="/admin/static/app-settings.js"></script>',
      '<link rel="stylesheet" href="/admin/static/theme.css">',
      '<script src="/admin/static/js/trusted-types-init.js"></script>',
      '<script src="/admin/static/js/client-log.js"></script>',
      '<script src="/admin/static/js/url-safety.js"></script>',
      '<link rel="stylesheet" href="/admin/static/workspace/workspace.css">',
      '<script src="/admin/static/workspace/navigation-boot.js"></script>',
      '<script defer src="/admin/static/workspace/navigation.js"></script>',
    ].join('');
    if (out.includes('</head>')) out = out.replace('</head>', wiring + '</head>');
    else out = wiring + out;
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
    res.end(out);
  });
});

server.listen(PORT, '0.0.0.0', () => console.log(`visual harness on http://0.0.0.0:${PORT}`));
