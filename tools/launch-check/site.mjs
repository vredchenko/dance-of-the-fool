#!/usr/bin/env node
/**
 * Launch check for the web reader. See docs/LAUNCH_CHECK.md.
 *
 *   node site.mjs [--base URL] [--out DIR] [--engines chromium,firefox,webkit] [--no-external]
 *
 * Checks every internal and outbound link (download links included), the share
 * card, the 404 page and page weight, then runs a reader smoke test per device
 * profile: layout, search, settings, side-by-side, dark mode, resume.
 * Writes site-report.md and screenshots to --out and exits 1 if anything FAILs.
 */
import { chromium, firefox, webkit, devices } from 'playwright';
import { createServer } from 'node:http';
import { mkdir, readFile, stat, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { extname, join, resolve, sep } from 'node:path';
import { gzipSync } from 'node:zlib';

// ---- What the smoke test drives. Update when the reader's structure changes. ----
const PAGES = { landing: '', chapter: 'chunk/01/', book: 'book/' };
const UI = {
  search: '#searchInput',
  searchHit: '#searchResultsContent a[href*="#page-"]',
  settings: '#settingsToggle',
  settingsMenu: '#settingsMenu',
  parallel: '[data-reading-mode="parallel"]',
  english: '[data-reading-mode="en"]',
  ukColumn: '.lang-uk',
  text: '.english-text',
  dark: '#darkModeToggle',
  resume: '#resumeSlot a',
};
const SEARCH_TERM = 'Ix-Chel';
const RESUME_PAGE = 120;
// WhatsApp and some other messengers drop preview images above roughly this size.
const SHARE_IMAGE_MAX_BYTES = 300 * 1024;

const PROFILES = [
  { name: 'iPhone, Safari', engine: 'webkit', device: 'iPhone 13', fallback: 'chromium' },
  { name: 'Android, Chrome', engine: 'chromium', device: 'Pixel 7' },
  { name: 'Desktop, Chrome', engine: 'chromium', viewport: { width: 1440, height: 900 } },
  { name: 'Desktop, Firefox', engine: 'firefox', viewport: { width: 1440, height: 900 } },
  { name: 'Desktop, Safari', engine: 'webkit', viewport: { width: 1440, height: 900 } },
];

// ---- Arguments ----
const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(`--${name}`);
  return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : fallback;
};
const DIST = arg('dist', null);
const BASE_PATH = arg('base-path', '/dance-of-the-fool/');
const server = DIST ? await servePages(DIST, BASE_PATH) : null;
const BASE = server
  ? `http://127.0.0.1:${server.address().port}${BASE_PATH}`
  : new URL(arg('base', 'https://vredchenko.github.io/dance-of-the-fool/')).href.replace(/\/?$/, '/');
const OUT = arg('out', fileURLToPath(new URL('../../dist/launch-check/', import.meta.url)));
const ENGINES = arg('engines', 'chromium,firefox,webkit').split(',');
const CHECK_EXTERNAL = !argv.includes('--no-external');
const HEADERS = { 'user-agent': 'Mozilla/5.0 (compatible; dance-of-the-fool-launch-check)' };

// ---- --dist: serve a local build the way GitHub Pages does ----
// Directory URLs without a trailing slash get a 301, unknown paths get 404.html
// with status 404, and text is gzipped so page-weight figures stay comparable.
async function servePages(dir, basePath) {
  const types = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css',
    '.json': 'application/json', '.svg': 'image/svg+xml', '.xml': 'application/xml', '.txt': 'text/plain',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.ico': 'image/x-icon',
    '.woff2': 'font/woff2', '.zip': 'application/zip', '.pdf': 'application/pdf', '.epub': 'application/epub+zip',
  };
  const root = resolve(dir);
  const srv = createServer(async (req, res) => {
    const url = new URL(req.url, 'http://localhost');
    const send = async (file, status = 200) => {
      let body = await readFile(file);
      const type = types[extname(file)] || 'application/octet-stream';
      const headers = { 'content-type': type };
      if (/text|json|xml|svg|javascript/.test(type) && /gzip/.test(req.headers['accept-encoding'] || '')) {
        body = gzipSync(body);
        headers['content-encoding'] = 'gzip';
      }
      res.writeHead(status, headers);
      res.end(req.method === 'HEAD' ? undefined : body);
    };
    const notFound = () => send(join(root, '404.html'), 404).catch(() => { res.writeHead(404); res.end('Not found'); });
    if (!url.pathname.startsWith(basePath)) return notFound();
    const file = resolve(root, `.${decodeURIComponent(url.pathname.slice(basePath.length - 1))}`);
    if (file !== root && !file.startsWith(root + sep)) return notFound();
    try {
      if ((await stat(file)).isDirectory()) {
        if (!url.pathname.endsWith('/')) {
          res.writeHead(301, { location: `${url.pathname}/${url.search}` });
          return res.end();
        }
        return await send(join(file, 'index.html'));
      }
      return await send(file);
    } catch {
      return notFound();
    }
  });
  await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
  return srv;
}

// ---- Results ----
const results = [];
const record = (area, check, status, detail = '') => {
  results.push({ area, check, status, detail });
  console.log(`${status.padEnd(4)} ${area} · ${check}${detail ? ` · ${detail}` : ''}`);
};
const kb = (n) => `${Math.round(n / 1024).toLocaleString('en')} KB`;

// ---- Links ----
const decode = (s) => s.replace(/&amp;/g, '&').replace(/&#38;/g, '&');
const extractLinks = (html) => {
  const body = html.replace(/<script[\s\S]*?<\/script>/gi, '');
  return [...body.matchAll(/<(a|link|img|script|source)\b[^>]*?\s(?:href|src)="([^"]+)"/gi)].map((m) => ({
    tag: m[1].toLowerCase(),
    url: decode(m[2]),
  }));
};
const hasId = (html, id) => new RegExp(`\\sid="${id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}"`).test(html);

async function get(url, method = 'GET', redirect = 'follow') {
  return fetch(url, { method, redirect, headers: HEADERS, signal: AbortSignal.timeout(30000) });
}

async function checkLinks() {
  const pages = new Map(); // url -> html
  const internal = new Map(); // url (no hash) -> Set(referring page)
  const external = new Map();
  const fragments = []; // { from, url, id }
  const redirects = new Set();
  const failures = [];
  const missing404 = `${BASE}launch-check-missing-${Date.now()}/`;
  const queue = [BASE, missing404];

  while (queue.length) {
    const url = queue.shift();
    if (pages.has(url)) continue;
    let res;
    try {
      res = await get(url, 'GET', 'manual');
      if (res.status >= 300 && res.status < 400) {
        redirects.add(url);
        res = await get(new URL(res.headers.get('location'), url).href);
      }
    } catch (e) {
      failures.push(`${url}: ${e.message}`);
      pages.set(url, '');
      continue;
    }
    const isHtml = (res.headers.get('content-type') || '').includes('text/html');
    const html = isHtml ? await res.text() : (await res.arrayBuffer(), '');
    pages.set(url, html);
    if (url === missing404) {
      check404(res.status, html);
    } else if (!res.ok) {
      failures.push(`${res.status} ${url} (linked from ${[...(internal.get(url) || ['start'])].slice(0, 3).join(', ')})`);
    }
    if (!isHtml) continue;

    for (const { tag, url: href } of extractLinks(html)) {
      if (/^(mailto|tel|javascript|data):/i.test(href)) continue;
      const abs = new URL(href, url);
      const id = abs.hash.slice(1);
      abs.hash = '';
      const target = abs.href;
      // From the 404 page follow only links into the site; check404 judges the rest.
      if (url === missing404 && !target.startsWith(BASE)) continue;
      if (target.startsWith(BASE)) {
        if (!internal.has(target)) internal.set(target, new Set());
        internal.get(target).add(url.replace(BASE, '/'));
        if (id) fragments.push({ from: url, url: target, id });
        queue.push(target);
      } else if (/^https?:/.test(target) && tag === 'a') {
        if (!external.has(target)) external.set(target, new Set());
        external.get(target).add(url.replace(BASE, '/'));
      }
    }
  }

  const htmlPages = [...pages.entries()].filter(([u, h]) => h && u !== missing404).length;
  if (failures.length) record('Links', 'internal links', 'FAIL', failures.slice(0, 10).join('; '));
  else record('Links', 'internal links', 'PASS', `${internal.size} targets across ${htmlPages} pages`);

  const badFragments = fragments.filter(({ url, id }) => pages.get(url) && !hasId(pages.get(url), id));
  if (badFragments.length) {
    record('Links', 'in-page anchors', 'FAIL', badFragments.map((f) => `${f.url}#${f.id}`).slice(0, 10).join('; '));
  } else {
    record('Links', 'in-page anchors', 'PASS', `${fragments.length} checked`);
  }

  if (redirects.size) {
    record('Links', 'links without redirects', 'WARN',
      `${redirects.size} internal links redirect (usually a missing trailing slash), e.g. ${[...redirects].slice(0, 3).join(', ')}`);
  } else {
    record('Links', 'links without redirects', 'PASS');
  }

  const externalRows = [];
  if (!CHECK_EXTERNAL) {
    record('Links', 'outbound links', 'SKIP', '--no-external');
  } else {
    for (const [url, from] of external) {
      const row = { url, from: [...from].length, status: 0, note: '' };
      try {
        let res = await get(url, 'HEAD');
        if (res.status >= 400) res = await get(url, 'GET');
        row.status = res.status;
        const isDownload = /\/releases\/(latest\/)?download\//.test(url);
        const size = Number(res.headers.get('content-length') || 0);
        if (isDownload) row.note = size ? kb(size) : 'size unknown';
        if (res.body) await res.body.cancel().catch(() => {});
      } catch (e) {
        row.note = e.message;
      }
      externalRows.push(row);
    }
    for (const row of externalRows) {
      const status = row.status >= 200 && row.status < 300 ? 'PASS'
        : [401, 403, 429, 999].includes(row.status) ? 'WARN' : 'FAIL';
      const why = status === 'WARN' ? 'refuses automated requests; open it by hand' : row.note;
      record(/\/releases\//.test(row.url) ? 'Downloads' : 'Links', row.url, status, `${row.status || 'no response'}${why ? ` · ${why}` : ''}`);
    }
  }
  return { pages, external: externalRows };
}

function check404(status, html) {
  if (status !== 404) {
    record('404', 'unknown path returns 404', 'FAIL', `got ${status}`);
    return;
  }
  record('404', 'unknown path returns 404', 'PASS');
  const basePath = new URL(BASE).pathname;
  const linksBack = extractLinks(html).some(({ tag, url }) => tag === 'a' && (url === BASE || url === basePath || url.startsWith(`${basePath}`) || url.startsWith(BASE)));
  if (linksBack) record('404', 'links back into the site', 'PASS');
  else record('404', 'links back into the site', 'FAIL', 'the 404 page has no link to the site (GitHub stock page?)');
}

// ---- Share card ----
function imageSize(buf) {
  const b = Buffer.from(buf);
  if (b.slice(0, 8).toString('hex') === '89504e470d0a1a0a') return { type: 'PNG', w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
  if (b.slice(0, 4).toString('ascii') === 'RIFF' && b.slice(8, 12).toString('ascii') === 'WEBP') {
    const chunk = b.slice(12, 16).toString('ascii');
    if (chunk === 'VP8X') return { type: 'WebP', w: 1 + b.readUIntLE(24, 3), h: 1 + b.readUIntLE(27, 3) };
    if (chunk === 'VP8 ') return { type: 'WebP', w: b.readUInt16LE(26) & 0x3fff, h: b.readUInt16LE(28) & 0x3fff };
    if (chunk === 'VP8L') { const v = b.readUInt32LE(21); return { type: 'WebP', w: (v & 0x3fff) + 1, h: ((v >> 14) & 0x3fff) + 1 }; }
  }
  if (b[0] === 0xff && b[1] === 0xd8) {
    for (let i = 2; i < b.length - 9;) {
      if (b[i] !== 0xff) { i++; continue; }
      const marker = b[i + 1];
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        return { type: 'JPEG', h: b.readUInt16BE(i + 5), w: b.readUInt16BE(i + 7) };
      }
      i += 2 + b.readUInt16BE(i + 2);
    }
  }
  return { type: 'unknown', w: 0, h: 0 };
}

async function checkShareCard(landingHtml) {
  const meta = {};
  for (const [tag] of landingHtml.matchAll(/<meta\b[^>]*>/gi)) {
    const key = tag.match(/\s(?:property|name)="([^"]+)"/i)?.[1];
    const content = tag.match(/\scontent="([^"]*)"/i)?.[1];
    if (key && content !== undefined) meta[key] = decode(content);
  }
  const missing = ['og:title', 'og:description', 'og:image'].filter((k) => !meta[k]);
  if (missing.length) record('Share card', 'required tags', 'FAIL', `missing ${missing.join(', ')}`);
  else record('Share card', 'required tags', 'PASS', `title "${meta['og:title']}"`);
  if (!meta['og:url']) record('Share card', 'og:url', 'WARN', 'missing; some apps then show the redirect target or nothing');
  if (!meta['og:image']) return {};

  let info = {};
  try {
    const res = await get(new URL(meta['og:image'], BASE).href);
    const buf = await res.arrayBuffer();
    info = { status: res.status, bytes: buf.byteLength, ...imageSize(buf) };
  } catch (e) {
    record('Share card', 'image loads', 'FAIL', e.message);
    return {};
  }
  if (info.status !== 200) { record('Share card', 'image loads', 'FAIL', `${info.status} ${meta['og:image']}`); return info; }
  record('Share card', 'image loads', 'PASS', `${info.type} ${info.w}×${info.h}, ${kb(info.bytes)}`);
  if (info.bytes > SHARE_IMAGE_MAX_BYTES) {
    record('Share card', 'image weight', 'WARN', `${kb(info.bytes)}; WhatsApp and some messengers skip previews above ~${kb(SHARE_IMAGE_MAX_BYTES)}`);
  }
  const ratio = info.w / info.h;
  if (meta['twitter:card'] === 'summary_large_image' && (ratio < 1.7 || ratio > 2.1)) {
    record('Share card', 'image shape', 'WARN', `${ratio.toFixed(2)}:1 with summary_large_image; X, LinkedIn and Facebook crop to about 1.91:1`);
  }
  return { meta, ...info };
}

// ---- Page weight (Chromium only: needs the DevTools protocol) ----
async function pageWeight(browser) {
  const rows = [];
  for (const [key, path] of Object.entries(PAGES)) {
    for (const [label, opts] of [['desktop', { viewport: { width: 1440, height: 900 } }], ['phone', devices['Pixel 7']]]) {
      const ctx = await browser.newContext(opts);
      const page = await ctx.newPage();
      const cdp = await ctx.newCDPSession(page);
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      const urls = new Map();
      let transfer = 0, requests = 0, docBytes = 0, docDecoded = 0;
      cdp.on('Network.responseReceived', (e) => urls.set(e.requestId, { url: e.response.url, type: e.type }));
      cdp.on('Network.dataReceived', (e) => { if (urls.get(e.requestId)?.type === 'Document') docDecoded += e.dataLength; });
      cdp.on('Network.loadingFinished', (e) => {
        transfer += e.encodedDataLength;
        requests += 1;
        if (urls.get(e.requestId)?.type === 'Document') docBytes += e.encodedDataLength;
      });
      await page.goto(BASE + path, { waitUntil: 'load', timeout: 120000 });
      await page.waitForTimeout(1500);
      const dom = await page.evaluate(() => document.getElementsByTagName('*').length);
      rows.push({ page: `/${path}`, view: label, requests, transfer, docBytes, docDecoded, dom });
      await ctx.close();
    }
  }
  return rows;
}

// ---- Device smoke test ----
async function smoke(profile, browser, engineLabel) {
  const area = `${profile.name}${engineLabel}`;
  const slug = profile.name.toLowerCase().replace(/[^a-z]+/g, '-');
  const opts = profile.device ? { ...devices[profile.device] } : { viewport: profile.viewport };
  const ctx = await browser.newContext(opts);
  const page = await ctx.newPage();
  const problems = [];
  page.on('pageerror', (e) => problems.push(`script error: ${e.message.split('\n')[0]}`));
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`console: ${m.text().slice(0, 120)}`); });
  page.on('requestfailed', (r) => problems.push(`request failed: ${r.url()} ${r.failure()?.errorText || ''}`));
  page.on('response', (r) => { if (r.status() >= 400) problems.push(`${r.status()} ${r.url()}`); });
  const open = (path) => page.goto(BASE + path, { waitUntil: 'load', timeout: 120000 });
  const step = async (check, fn) => {
    try {
      const out = await fn();
      if (out && out.status) record(area, check, out.status, out.detail);
      else record(area, check, 'PASS', out || '');
    } catch (e) {
      record(area, check, 'FAIL', e.message.split('\n')[0]);
    }
  };
  const inViewport = (sel) => page.locator(sel).first().evaluate((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.left >= -1 && r.right <= document.documentElement.clientWidth + 1 && r.top >= -1 && r.bottom <= innerHeight + 1;
  });
  // Judge by the page the link asked for, not by location.hash: the reader
  // rewrites the hash as pages scroll past, which can hide a wrong landing.
  const landedOn = (href) => page.evaluate((id) => {
    const el = id && document.getElementById(id);
    if (!el) return { ok: false, why: `no element for #${id}` };
    const top = el.getBoundingClientRect().top;
    const near = [...document.querySelectorAll('[id^="page-"]')]
      .find((p) => p.getBoundingClientRect().bottom > 100);
    const where = near && near.id !== id ? `; the screen shows #${near.id}` : '';
    return { ok: top > -40 && top < innerHeight / 2, why: `#${id} is at ${Math.round(top)} px${where}` };
  }, (href.match(/#(page-\d+)/) || [])[1]);

  // Layout: the page fits the viewport and every header control is reachable.
  for (const [key, path] of Object.entries(PAGES)) {
    await step(`layout: /${path}`, async () => {
      await open(path);
      const m = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const off = [...document.querySelectorAll('header a, header button, header input')]
          .filter((e) => e.offsetParent !== null)
          .filter((e) => { const r = e.getBoundingClientRect(); return r.right > vw + 1 || r.left < -1; })
          .map((e) => (e.getAttribute('aria-label') || e.textContent || e.id || '?').trim().slice(0, 24));
        return { vw, sw: document.documentElement.scrollWidth, off };
      });
      await page.screenshot({ path: join(OUT, 'screens', `${slug}-${key}.png`) });
      if (m.sw > m.vw + 1 || m.off.length) {
        return { status: 'FAIL', detail: `page is ${m.sw} px wide in a ${m.vw} px viewport${m.off.length ? `; off-screen: ${m.off.join(', ')}` : ''}` };
      }
      return `fits ${m.vw} px`;
    });
  }

  await step('search', async () => {
    await open(PAGES.landing);
    await page.fill(UI.search, SEARCH_TERM);
    const hits = page.locator(UI.searchHit);
    await hits.first().waitFor({ state: 'visible', timeout: 5000 });
    const n = await hits.count();
    const href = await hits.first().getAttribute('href');
    await Promise.all([page.waitForURL(/#page-\d+/, { timeout: 60000 }), hits.first().click()]);
    await page.waitForLoadState('load');
    await page.waitForTimeout(1500);
    const a = await landedOn(href);
    return a.ok ? `${n} hits for "${SEARCH_TERM}"; first opens ${a.why}` : { status: 'FAIL', detail: `result opened, but ${a.why}` };
  });

  // A control a person cannot reach is reported as such; the feature behind it is
  // then exercised with a scripted click so the rest of the step still runs.
  const press = async (sel) => {
    const reachable = await inViewport(sel);
    if (reachable) await page.locator(sel).first().click({ timeout: 5000 });
    else await page.locator(sel).first().dispatchEvent('click');
    return reachable;
  };

  await step('settings and side-by-side', async () => {
    await open(PAGES.chapter);
    const issues = [];
    if (!(await press(UI.settings))) issues.push('settings button is off-screen');
    await page.locator(UI.settingsMenu).waitFor({ state: 'visible', timeout: 3000 });
    if (!(await inViewport(UI.settingsMenu))) issues.push('settings menu does not fit the viewport');
    await press(UI.parallel);
    const ukShown = await page.locator(UI.ukColumn).first().isVisible();
    await page.screenshot({ path: join(OUT, 'screens', `${slug}-parallel.png`) });
    await press(UI.english);
    const ukHidden = !(await page.locator(UI.ukColumn).first().isVisible());
    if (!ukShown) issues.push('side-by-side does not show the Ukrainian column');
    if (!ukHidden) issues.push('English mode still shows the Ukrainian column');
    if (ukShown && ukHidden && issues.length) issues.push('reading modes work when reached');
    return issues.length ? { status: 'FAIL', detail: issues.join('; ') } : 'menu fits; both reading modes switch';
  });

  await step('dark mode', async () => {
    await open(PAGES.chapter);
    const reachable = await press(UI.dark);
    const contrast = await page.locator(UI.text).first().evaluate((el) => {
      const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
      const lum = ([r, g, b]) => [r, g, b].map((c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; })
        .reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0);
      let bg = null;
      for (let n = el; n && !bg; n = n.parentElement) {
        const c = rgb(getComputedStyle(n).backgroundColor);
        if (c.length >= 3 && (c.length === 3 || c[3] > 0.5)) bg = c;
      }
      const fg = lum(rgb(getComputedStyle(el).color)), back = lum(bg || [255, 255, 255]);
      return (Math.max(fg, back) + 0.05) / (Math.min(fg, back) + 0.05);
    });
    await open(PAGES.landing);
    const persisted = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    await page.screenshot({ path: join(OUT, 'screens', `${slug}-dark.png`) });
    await page.evaluate(() => { localStorage.setItem('theme', 'light'); });
    const issues = [];
    if (!reachable) issues.push('toggle is off-screen');
    if (!persisted) issues.push('does not persist to the next page');
    if (contrast < 4.5) issues.push(`text contrast ${contrast.toFixed(1)}:1 (below 4.5:1)`);
    return issues.length ? { status: 'FAIL', detail: issues.join('; ') } : `persists; text contrast ${contrast.toFixed(1)}:1`;
  });

  await step('resume', async () => {
    await open(`${PAGES.book}#page-${RESUME_PAGE}`);
    await page.waitForTimeout(1000);
    await page.evaluate(() => window.scrollBy(0, 40));
    await page.waitForTimeout(800);
    await open(PAGES.landing);
    const link = page.locator(UI.resume);
    await link.waitFor({ state: 'visible', timeout: 5000 });
    const text = (await link.textContent()).trim();
    const href = await link.getAttribute('href');
    await Promise.all([page.waitForURL(/#page-\d+/, { timeout: 60000 }), link.click()]);
    await page.waitForLoadState('load');
    await page.waitForTimeout(1500);
    const a = await landedOn(href);
    return a.ok ? `"${text}" opens ${a.why}` : { status: 'FAIL', detail: `resume link opened, but ${a.why}` };
  });

  if (problems.length) record(area, 'no script errors or failed requests', 'FAIL', [...new Set(problems)].slice(0, 6).join('; '));
  else record(area, 'no script errors or failed requests', 'PASS');
  await ctx.close();
}

// ---- Report ----
function report({ engines, weight, share }) {
  const count = (s) => results.filter((r) => r.status === s).length;
  const esc = (s) => String(s).replace(/\|/g, '\\|');
  const lines = [
    '# Launch check: site',
    '',
    `Site: ${BASE}${DIST ? ` (local build of ${DIST}, served like GitHub Pages)` : ''}  `,
    `Run: ${new Date().toISOString().replace(/\.\d+Z$/, 'Z')}  `,
    `Engines: ${Object.entries(engines).map(([e, ok]) => `${e} ${ok ? 'yes' : 'not installed'}`).join(', ')}`,
    '',
    `**${count('FAIL')} fail · ${count('WARN')} warn · ${count('PASS')} pass · ${count('SKIP')} skipped**`,
    '',
    '## Needs attention',
    '',
    '| | Area | Check | Detail |',
    '|---|---|---|---|',
    ...results.filter((r) => r.status === 'FAIL' || r.status === 'WARN')
      .map((r) => `| ${r.status} | ${esc(r.area)} | ${esc(r.check)} | ${esc(r.detail)} |`),
    '',
    '## Page weight',
    '',
    'Cold cache, Chromium. Transfer is bytes on the wire (compressed); HTML is the decoded document.',
    '',
    '| Page | View | Requests | Transfer | HTML transfer | HTML decoded | DOM nodes |',
    '|---|---|---:|---:|---:|---:|---:|',
    ...(weight || []).map((r) => `| ${r.page} | ${r.view} | ${r.requests} | ${kb(r.transfer)} | ${kb(r.docBytes)} | ${kb(r.docDecoded)} | ${r.dom.toLocaleString('en')} |`),
    '',
    share?.bytes ? `Share image: ${share.type} ${share.w}×${share.h}, ${kb(share.bytes)}.` : '',
    '',
    '## Everything',
    '',
    '| | Area | Check | Detail |',
    '|---|---|---|---|',
    ...results.map((r) => `| ${r.status} | ${esc(r.area)} | ${esc(r.check)} | ${esc(r.detail)} |`),
    '',
  ];
  return lines.join('\n');
}

// ---- Main ----
await mkdir(join(OUT, 'screens'), { recursive: true });
const types = { chromium, firefox, webkit };
const browsers = {};
for (const name of ['chromium', 'firefox', 'webkit']) {
  if (!ENGINES.includes(name)) continue;
  try { browsers[name] = await types[name].launch(); } catch { browsers[name] = null; }
}
const engines = Object.fromEntries(Object.entries(browsers).map(([k, v]) => [k, !!v]));

const { pages } = await checkLinks();
const share = await checkShareCard(pages.get(BASE) || '');

let weight = [];
if (browsers.chromium) weight = await pageWeight(browsers.chromium);
else record('Page weight', 'measure', 'SKIP', 'needs Chromium');

for (const profile of PROFILES) {
  let browser = browsers[profile.engine];
  let label = '';
  if (!browser && profile.fallback && browsers[profile.fallback]) {
    browser = browsers[profile.fallback];
    label = ` (${profile.fallback} emulation)`;
  }
  if (!browser) { record(profile.name, 'smoke test', 'SKIP', `${profile.engine} not installed`); continue; }
  await smoke(profile, browser, label);
}
for (const b of Object.values(browsers)) await b?.close();
server?.close();

const md = report({ engines, weight, share });
await writeFile(join(OUT, 'site-report.md'), md);
console.log(`\nReport: ${join(OUT, 'site-report.md')}`);
process.exit(results.some((r) => r.status === 'FAIL') ? 1 : 0);
