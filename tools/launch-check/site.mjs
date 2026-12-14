#!/usr/bin/env node
/**
 * Launch check for the web reader. See docs/LAUNCH_CHECK.md.
 *
 *   node site.mjs [--base URL | --dist DIR [--base-path /dance-of-the-fool/]]
 *                 [--out DIR] [--engines chromium,firefox,webkit] [--no-external]
 *
 * Checks every internal and outbound link (the hero's four download links
 * included), the share card, the 404 page, old /book/ and /chunk/ addresses,
 * page weight and that the site publishes no e-mail address. Then runs a reader
 * smoke test per device profile: layout, search, settings and side-by-side,
 * dark mode, resume and the select-to-comment feedback dialog.
 * Writes site-report.md and screenshots to --out and exits 1 if anything FAILs.
 */
import { chromium, firefox, webkit, devices } from 'playwright';
import { createServer } from 'node:http';
import { mkdir, readdir, readFile, stat, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { extname, join, relative, resolve, sep } from 'node:path';
import { gzipSync } from 'node:zlib';

// ---- What the smoke test drives. Update when the reader's structure changes. ----
const PAGES = { landing: '', chapter: 'part-1/chapter-1/', about: 'about/' };
const CHAPTER_PATH = /\/part-\d+\/chapter-\d+\/$/;
const UI = {
  search: '#searchInput',
  searchHit: '#searchResultsContent a[href*="#page-"]',
  // The header gear on wide screens; the Menu button (and the bottom bar) below 1024 px.
  settings: '[data-settings-toggle]',
  settingsMenu: '#settingsMenu',
  parallel: '[data-reading-mode="parallel"]',
  english: '[data-reading-mode="en"]',
  ukColumn: '.page-flow .lang-uk',
  text: '.page-flow .english-text',
  paragraph: '.page-flow .english-text p',
  // The header button on wide screens; a switch in the settings sheet below 1024 px.
  dark: '#darkModeToggle',
  darkSwitch: 'label:has(#darkModeSwitch)',
  page: '.page-flow .page-spread[id^="page-"]',
  resume: '#resumeSlot a',
  feedbackTrigger: '#fb-trigger',
  feedbackDialog: '#fb-dialog',
  feedbackIssue: '#fb-github',
  feedbackMark: 'mark.fb-mark',
  heroDownloads: 'a[href*="/releases/latest/download/"]',
};
const SEARCH_TERM = 'Ix-Chel';
// Resume and the feedback round trip read a page from the middle of this chapter.
const DEEP_CHAPTER = 'part-3/chapter-16/';
// The release files the landing page offers (release.yml uploads them).
const DOWNLOADS = [
  'dance-of-the-fool.epub',
  'dance-of-the-fool.pdf',
  'dance-of-the-fool-annotated.epub',
  'dance-of-the-fool-annotated.pdf',
];
const NEW_ISSUE = 'https://github.com/vredchenko/dance-of-the-fool/issues/new';
// Old addresses that must still reach the right page (shared links, bookmarks).
const LEGACY = ['book/#page-200', 'chunk/01/'];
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
  const assets = new Map(); // url -> text of scripts, styles, JSON and other text files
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
    const type = res.headers.get('content-type') || '';
    const isHtml = type.includes('text/html');
    const isText = /text|json|xml|javascript|svg/.test(type);
    const body = isText ? await res.text() : (await res.arrayBuffer(), '');
    const html = isHtml ? body : '';
    pages.set(url, html);
    if (isText && !isHtml) assets.set(url, body);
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
  return { pages, assets, external: externalRows };
}

// ---- The hero's download links ----
function checkHeroDownloads(landingHtml) {
  const offered = new Set(
    extractLinks(landingHtml)
      .filter(({ tag, url }) => tag === 'a' && /\/releases\/latest\/download\//.test(url))
      .map(({ url }) => url.split('/').pop()),
  );
  const missing = DOWNLOADS.filter((f) => !offered.has(f));
  const extra = [...offered].filter((f) => !DOWNLOADS.includes(f));
  if (missing.length) record('Downloads', 'landing offers the four files', 'FAIL', `missing ${missing.join(', ')}`);
  else record('Downloads', 'landing offers the four files', 'PASS', `${DOWNLOADS.join(', ')}${extra.length ? `; also ${extra.join(', ')}` : ''}`);
  if (!CHECK_EXTERNAL) record('Downloads', 'files download', 'SKIP', '--no-external');
}

// ---- Content: side by side, every page with Ukrainian text has English beside it ----
// The search indexes hold the text of each page by language, so this works on
// the live site too. A page with Ukrainian and no English shows an empty English
// column side by side (its English sits under another page's marker).
async function checkContent() {
  const load = async (lang) => (await get(`${BASE}search-${lang}.json`)).json();
  let en, uk;
  try {
    [en, uk] = await Promise.all([load('en'), load('uk')]);
  } catch (e) {
    record('Content', 'English beside every Ukrainian page', 'FAIL', `search indexes do not load: ${e.message}`);
    return;
  }
  const withEnglish = new Set(en.map((e) => e.p));
  const gaps = [...new Set(uk.filter((e) => e.t.length > 300 && !withEnglish.has(e.p)).map((e) => e.p))].sort((a, b) => a - b);
  const ranges = [];
  for (const n of gaps) {
    const last = ranges[ranges.length - 1];
    if (last && n === last[1] + 1) last[1] = n;
    else ranges.push([n, n]);
  }
  const list = ranges.map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`)).join(', ');
  if (gaps.length) record('Content', 'English beside every Ukrainian page', 'FAIL', `${gaps.length} pages show an empty English column side by side: ${list}`);
  else record('Content', 'English beside every Ukrainian page', 'PASS', `${uk.length} Ukrainian pages`);
}

// ---- Privacy: no e-mail address anywhere on the site ----
// Contact goes through GitHub issues and discussions only (owner's decision, #40).
const MAILTO = /mailto:/gi;
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}/g;
// Image density suffixes and package paths look like addresses; they are not.
const NOT_AN_ADDRESS = /\.(?:png|jpe?g|webp|avif|gif|svg|css|js|mjs|json|woff2?)$/i;

async function checkPrivacy(pages, assets) {
  const files = new Map(); // label -> text
  if (DIST) {
    const root = resolve(DIST);
    const walk = async (dir) => {
      for (const entry of await readdir(dir, { withFileTypes: true })) {
        const path = join(dir, entry.name);
        if (entry.isDirectory()) await walk(path);
        else if (/\.(?:html?|js|mjs|css|json|xml|txt|svg|webmanifest|map)$/i.test(entry.name)) {
          files.set(relative(root, path), await readFile(path, 'utf8'));
        }
      }
    };
    await walk(root);
  } else {
    for (const [url, text] of [...pages, ...assets]) if (text) files.set(url.replace(BASE, '/'), text);
    // Loaded by script, so the crawl does not see them.
    for (const name of ['search-en.json', 'search-uk.json']) {
      try {
        const res = await get(BASE + name);
        if (res.ok) files.set(`/${name}`, await res.text());
      } catch { /* reported by the smoke test's search step */ }
    }
  }
  const hits = [];
  for (const [label, text] of files) {
    if (MAILTO.test(text)) hits.push(`mailto: in ${label}`);
    MAILTO.lastIndex = 0;
    for (const [address] of text.matchAll(EMAIL)) {
      if (!NOT_AN_ADDRESS.test(address)) hits.push(`${address} in ${label}`);
    }
  }
  const scope = DIST ? `${files.size} text files in ${DIST}` : `${files.size} pages, scripts and indexes`;
  if (hits.length) record('Privacy', 'no e-mail address published', 'FAIL', `${[...new Set(hits)].slice(0, 8).join('; ')} (${scope})`);
  else record('Privacy', 'no e-mail address published', 'PASS', `no mailto: link or address in ${scope}`);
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
async function pageWeight(browser, targets) {
  const rows = [];
  for (const [key, path] of targets) {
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
      rows.push({ page: `/${path}`, key, view: label, requests, transfer, docBytes, docDecoded, dom });
      await ctx.close();
    }
  }
  return rows;
}

// ---- Old addresses: /book/ and /chunk/NN/ redirect to the chapter pages ----
async function checkLegacy(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const basePath = new URL(BASE).pathname;
  const retired = /\/(book|chunk)\//;
  for (const path of LEGACY) {
    const asked = (path.match(/#page-(\d+)/) || [])[1];
    try {
      await page.goto(BASE + path, { waitUntil: 'load', timeout: 60000 });
      await page.waitForURL((u) => !retired.test(u.pathname), { timeout: 10000 });
      await page.waitForLoadState('load');
      await page.waitForTimeout(1500);
      const at = new URL(page.url());
      const opened = (at.hash.match(/^#page-(\d+)/) || [])[1];
      const where = `${at.pathname.replace(basePath, '/')}${at.hash}`;
      const top = opened
        ? await page.evaluate((id) => document.getElementById(id)?.getBoundingClientRect().top ?? null, `page-${opened}`)
        : null;
      if (opened && (top === null || top < -40 || top > 450)) {
        record('Old addresses', `/${path}`, 'FAIL', `${where}, but #page-${opened} is ${top === null ? 'missing' : `at ${Math.round(top)} px`}`);
      } else if (asked && opened !== asked) {
        record('Old addresses', `/${path}`, 'WARN', `${where}: page ${asked} has no English text of its own, so the nearest page before it opens`);
      } else {
        record('Old addresses', `/${path}`, 'PASS', `redirects to ${where}`);
      }
    } catch (e) {
      record('Old addresses', `/${path}`, 'FAIL', `no redirect to a reading page (${page.url()})`);
    }
  }
  await ctx.close();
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
  // The first match a person can see, else the first match: the reader has a
  // wide-screen and a compact version of some controls.
  const pick = async (sel) => {
    const shown = page.locator(sel).filter({ visible: true });
    return (await shown.count()) ? shown.first() : page.locator(sel).first();
  };
  const inViewport = async (sel) => (await pick(sel)).evaluate((el) => {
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
  // A full load of a deep link, as from another site (goto on the same path with
  // only a new hash would just scroll).
  const arrive = async (path) => {
    await page.goto('about:blank');
    await open(path);
    await page.waitForTimeout(1500);
  };

  // Layout: the page fits the viewport and every header and bottom-bar control is reachable.
  for (const [key, path] of Object.entries(PAGES)) {
    await step(`layout: /${path}`, async () => {
      await open(path);
      const m = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const off = [...document.querySelectorAll('header a, header button, header input, #bottomBar a, #bottomBar button')]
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
    await hits.first().waitFor({ state: 'visible', timeout: 10000 });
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
    const target = await pick(sel);
    if (reachable) await target.click({ timeout: 5000 });
    else await target.dispatchEvent('click');
    return reachable;
  };
  // Let transitions finish (the compact menu slides up) before judging positions.
  const settle = (sel) => page.locator(sel).first().evaluate((el) =>
    Promise.all(el.getAnimations({ subtree: true }).map((a) => a.finished.catch(() => {}))));
  const openSettings = async (issues) => {
    if (!(await press(UI.settings))) issues.push('settings button is off-screen');
    await page.locator(UI.settingsMenu).waitFor({ state: 'visible', timeout: 3000 });
    await settle(UI.settingsMenu);
    if (!(await inViewport(UI.settingsMenu))) issues.push('settings menu does not fit the viewport');
  };

  await step('settings and side-by-side', async () => {
    await open(PAGES.chapter);
    const issues = [];
    await openSettings(issues);
    await press(UI.parallel);
    await page.waitForTimeout(300);
    const ukShown = await page.locator(UI.ukColumn).first().isVisible();
    await page.screenshot({ path: join(OUT, 'screens', `${slug}-parallel.png`) });
    if (!(await page.locator(UI.settingsMenu).isVisible())) await openSettings([]);
    await press(UI.english);
    await page.waitForTimeout(300);
    const ukHidden = !(await page.locator(UI.ukColumn).first().isVisible());
    if (!ukShown) issues.push('side-by-side does not show the Ukrainian column');
    if (!ukHidden) issues.push('English mode still shows the Ukrainian column');
    if (ukShown && ukHidden && issues.length) issues.push('reading modes work when reached');
    return issues.length ? { status: 'FAIL', detail: issues.join('; ') } : 'menu fits; both reading modes switch';
  });

  await step('dark mode', async () => {
    await open(PAGES.chapter);
    let reachable;
    let via = 'header button';
    if (await page.locator(UI.dark).isVisible()) {
      reachable = await press(UI.dark);
    } else {
      via = 'menu switch';
      const issues = [];
      await openSettings(issues);
      reachable = !issues.length && (await press(UI.darkSwitch));
      await page.keyboard.press('Escape');
    }
    await page.waitForTimeout(300);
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
    if (!reachable) issues.push(`${via} is off-screen`);
    if (!persisted) issues.push('does not persist to the next page');
    if (contrast < 4.5) issues.push(`text contrast ${contrast.toFixed(1)}:1 (below 4.5:1)`);
    return issues.length ? { status: 'FAIL', detail: issues.join('; ') } : `via the ${via}; persists; text contrast ${contrast.toFixed(1)}:1`;
  });

  // A page from the middle of a long chapter, so a wrong landing shows.
  let deepPage = null;
  await step('resume', async () => {
    await open(DEEP_CHAPTER);
    // Pages without English text are hidden in the default view; pick a shown one.
    const ids = await page.locator(UI.page).evaluateAll((els) => els.filter((e) => e.offsetParent !== null).map((e) => e.id));
    deepPage = ids[Math.floor(ids.length * 0.6)];
    await arrive(`${DEEP_CHAPTER}#${deepPage}`);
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

  // Select a passage, open the dialog, check the GitHub link it builds, then
  // follow the link back to the site that the report carries.
  await step('feedback: select, comment, link back', async () => {
    await arrive(`${DEEP_CHAPTER}#${deepPage || 'page-1'}`);
    const quote = await page.evaluate((sel) => {
      const p = [...document.querySelectorAll(sel)].find((el) => {
        const r = el.getBoundingClientRect();
        return el.textContent.trim().length > 60 && r.top > 80 && r.bottom < innerHeight - 80;
      }) || document.querySelector(sel);
      p.scrollIntoView({ block: 'center' });
      const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node && node.data.trim().length < 30) node = walker.nextNode();
      const from = node.data.search(/\S/);
      const to = Math.min(node.data.length, from + 60);
      getSelection().setBaseAndExtent(node, from, node, to);
      return node.data.slice(from, to);
    }, UI.paragraph);
    const issues = [];
    const trigger = page.locator(UI.feedbackTrigger);
    await trigger.waitFor({ state: 'visible', timeout: 5000 });
    if (!(await press(UI.feedbackTrigger))) issues.push('Comment button is off-screen');
    const dialog = page.locator(`${UI.feedbackDialog}[open]`);
    await dialog.waitFor({ state: 'visible', timeout: 3000 });
    await settle(UI.feedbackDialog);
    if (!(await inViewport(UI.feedbackDialog))) issues.push('dialog does not fit the viewport');
    await page.screenshot({ path: join(OUT, 'screens', `${slug}-feedback.png`) });
    const issueUrl = await page.locator(UI.feedbackIssue).getAttribute('href');
    if (!issueUrl.startsWith(`${NEW_ISSUE}?`)) issues.push(`GitHub link goes to ${issueUrl.slice(0, 80)}`);
    const body = new URL(issueUrl).searchParams.get('body') || '';
    const words = quote.trim().split(/\s+/).slice(0, 4).join(' ');
    if (!body.replace(/\s+/g, ' ').includes(words)) issues.push('the report does not quote the selection');
    const back = (body.match(/https?:\/\/\S+[?&]hl=\S+#page-\d+/) || [])[0];
    await page.keyboard.press('Escape');
    if (!back) {
      issues.push('the report carries no link back to the passage');
    } else {
      // The report points at the site that built it; follow it on the site under test.
      const u = new URL(back);
      await arrive(`${u.pathname.replace(new URL(BASE).pathname, '')}${u.search}${u.hash}`);
      const mark = await page.locator(UI.feedbackMark).first().evaluate((el) => {
        const r = el.getBoundingClientRect();
        return { top: Math.round(r.top), seen: r.bottom > 0 && r.top < innerHeight };
      }).catch(() => null);
      if (!mark) issues.push('the link back highlights nothing');
      else if (!mark.seen) issues.push(`the link back highlights the passage off-screen (${mark.top} px)`);
    }
    return issues.length ? { status: 'FAIL', detail: issues.join('; ') }
      : `"${words.replace(/^["“‘'«]+/, '')} …" reported to GitHub; the link back highlights it on screen`;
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
    ...(weight || []).map((r) => `| ${r.page}${r.key === 'heaviest chapter' ? ' (heaviest chapter)' : ''} | ${r.view} | ${r.requests} | ${kb(r.transfer)} | ${kb(r.docBytes)} | ${kb(r.docDecoded)} | ${r.dom.toLocaleString('en')} |`),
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

const { pages, assets } = await checkLinks();
const share = await checkShareCard(pages.get(BASE) || '');
checkHeroDownloads(pages.get(BASE) || '');
await checkPrivacy(pages, assets);
await checkContent();

// Weigh the reader's pages plus the heaviest chapter the crawl found.
const heaviest = [...pages.entries()]
  .filter(([url, html]) => html && CHAPTER_PATH.test(new URL(url).pathname))
  .sort((a, b) => b[1].length - a[1].length)[0];
const weighed = Object.entries(PAGES);
if (heaviest) weighed.push(['heaviest chapter', heaviest[0].replace(BASE, '')]);

let weight = [];
const any = browsers.chromium || browsers.firefox || browsers.webkit;
if (any) await checkLegacy(any);
else record('Old addresses', 'redirects', 'SKIP', 'no browser installed');
if (browsers.chromium) weight = await pageWeight(browsers.chromium, weighed);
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
