// Renders the social card, public/og-card.jpg (1200x630), from the card plate
// (public/plates/card.svg) with the title set over its left side in the site's
// own fonts. Run it by hand after changing the plate or the title:
//
//   cd webui && node scripts/render-og-card.mjs
//
// Needs Playwright's Chromium, which is not a dependency of the site:
//   npm i --no-save playwright && npx playwright install chromium
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');
const out = resolve(root, 'public/og-card.jpg');
// Inlined: a page made with setContent() may not load file:// fonts.
const font = (p) =>
  `data:font/woff2;base64,${readFileSync(resolve(root, 'node_modules', p)).toString('base64')}`;
const plate = readFileSync(resolve(root, 'public/plates/card.svg'), 'utf8');

// ESM imports ignore NODE_PATH; require() honours it, so a global install works too.
let chromium;
try {
  ({ chromium } = createRequire(import.meta.url)('playwright'));
} catch {
  console.error('Playwright is not installed: npm i --no-save playwright && npx playwright install chromium');
  process.exit(1);
}

const html = `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: Cormorant; font-weight: 300 700; src: url(${font('@fontsource-variable/cormorant/files/cormorant-latin-wght-normal.woff2')}); unicode-range: U+0000-00FF, U+2000-206F; }
@font-face { font-family: Cormorant; font-weight: 300 700; src: url(${font('@fontsource-variable/cormorant/files/cormorant-cyrillic-wght-normal.woff2')}); unicode-range: U+0400-04FF; }
@font-face { font-family: Cormorant; font-style: italic; font-weight: 300 700; src: url(${font('@fontsource-variable/cormorant/files/cormorant-latin-wght-italic.woff2')}); unicode-range: U+0000-00FF, U+2000-206F; }
@font-face { font-family: Cormorant; font-style: italic; font-weight: 300 700; src: url(${font('@fontsource-variable/cormorant/files/cormorant-cyrillic-wght-italic.woff2')}); unicode-range: U+0400-04FF; }
@font-face { font-family: Arsenal; font-weight: 700; src: url(${font('@fontsource/arsenal/files/arsenal-latin-700-normal.woff2')}); }
html, body { margin: 0; }
#card { position: relative; width: 1200px; height: 630px; overflow: hidden; background: #232220; }
#card > svg { position: absolute; inset: 0; width: 1200px; height: 630px; }
#text { position: absolute; left: 96px; top: 118px; width: 760px; color: #ECE4D6; }
.kicker { font: 700 22px/1 Arsenal, sans-serif; letter-spacing: .26em; text-transform: uppercase; color: #DE8556; }
h1 { margin: 26px 0 0; font: 500 104px/.98 Cormorant, serif; letter-spacing: -.005em; }
.sub { margin-top: 26px; font: italic 500 40px/1.1 Cormorant, serif; color: #ADA393; }
</style></head><body><div id="card">${plate}<div id="text">
<div class="kicker">Unofficial English translation</div>
<h1>The Dance<br>of the Fool</h1>
<div class="sub">Танець недоумка · Ілларіон Павлюк</div>
</div></div></body></html>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
await page.setContent(html, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
const missing = await page.evaluate(() =>
  [
    ['700 22px Arsenal', 'U'],
    ['500 104px Cormorant', 'T'],
    ['italic 500 40px Cormorant', 'Та'],
  ]
    .filter(([f, text]) => !document.fonts.check(f, text))
    .map(([f]) => f)
);
if (missing.length) throw new Error(`Fonts did not load: ${missing.join(', ')}`);
await page.locator('#card').screenshot({ path: out, type: 'jpeg', quality: 88 });
await browser.close();
console.log(`Wrote ${out}`);
