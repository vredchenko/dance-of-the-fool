// Run with `npm test` (plain `node --test`, no extra dependencies).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  LIMITS,
  anchorsFor,
  deepLink,
  githubIssueUrl,
  locate,
  mailtoUrl,
  normaliseQuote,
  reportBody,
  reportTitle,
  trimEnd,
  trimMiddle,
} from './feedback.js';

const report = (over = {}) => ({
  type: 'typo',
  comment: 'Should be "wheezily".',
  quote: 'The heat hung like sticky, sickeningly sweet marmalade.',
  lang: 'en',
  pages: [5, 5],
  section: '01',
  chapter: 'Part 1, chapter 1',
  link: 'https://example.org/chunk/01/?hl=The+heat#page-5',
  source: {
    path: 'book/translations/v1/translation_chunk_01.md',
    lines: '46-74',
    url: 'https://github.com/o/r/blob/main/book/translations/v1/translation_chunk_01.md?plain=1#L46-L74',
  },
  reader: 'English only · light · text M · 390×844 @3x, touch',
  build: '1.1.0 (abc1234)',
  time: '2026-12-11 23:40 UTC',
  ...over,
});

// Ukrainian text percent-encodes to six characters a letter, so it is the
// case that actually hits the address limits.
const longUk = 'Спека висіла, як липкий, нудотно-солодкий мармелад. '.repeat(60);

test('normaliseQuote keeps paragraphs and drops stray whitespace', () => {
  assert.equal(normaliseQuote('  One  two three \n\n\n\n Four\r\nfive '), 'One two three\n\nFour\nfive');
});

test('trimMiddle keeps both ends and respects the limit', () => {
  const text = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu';
  const out = trimMiddle(text, 40);
  assert.ok(out.length <= 40, out);
  assert.ok(out.startsWith('alpha'), out);
  assert.ok(out.endsWith('mu'), out);
  assert.ok(out.includes('[…]'));
  assert.equal(trimMiddle('short', 40), 'short');
});

test('trimEnd cuts at a word and marks the cut', () => {
  const out = trimEnd('one two three four five six', 15);
  assert.ok(out.length <= 15, out);
  assert.ok(out.endsWith('…'));
  assert.equal(trimEnd('fits', 10), 'fits');
});

test('anchorsFor: short quotes whole, long ones as start and end', () => {
  assert.deepEqual(anchorsFor('A short\n\nquote.'), { start: 'A short quote.' });
  const { start, end } = anchorsFor(longUk);
  assert.ok(start.length <= LIMITS.anchor && start.startsWith('Спека'));
  assert.ok(end.length <= LIMITS.anchor && end.endsWith('мармелад.'));
});

test('deepLink points at the section page, the source page and the passage', () => {
  const url = new URL(
    deepLink({ origin: 'https://x.test', base: '/dance-of-the-fool/', section: '05', page: 57, lang: 'uk', quote: 'Слово' })
  );
  assert.equal(url.pathname, '/dance-of-the-fool/chunk/05/');
  assert.equal(url.hash, '#page-57');
  assert.equal(url.searchParams.get('hl'), 'Слово');
  assert.equal(url.searchParams.get('lang'), 'uk');
  assert.equal(url.searchParams.get('hl_end'), null);
});

test('locate finds a passage across text nodes, ignoring whitespace', () => {
  const segments = ['First paragraph ends here.', '\n', 'Second one ', 'starts', ' here.'];
  const hit = locate(segments, 'ends here. Second', undefined);
  assert.deepEqual(hit.start, { segment: 0, offset: 16 });
  assert.deepEqual(hit.end, { segment: 2, offset: 6 });
  assert.equal(hit.complete, true);

  const span = locate(segments, 'First', 'starts here.');
  assert.deepEqual(span.start, { segment: 0, offset: 0 });
  assert.deepEqual(span.end, { segment: 4, offset: 6 });

  assert.equal(locate(segments, 'not there'), null);
  assert.equal(locate(segments, 'First', 'missing').complete, false);
});

test('report carries the comment, the quote and every context field', () => {
  const r = report();
  const body = reportBody(r, { markdown: true });
  for (const part of [r.comment, `> ${r.quote}`, r.chapter, 'section 01', 'page 5', r.link, r.source.path, 'lines 46–74', r.reader, r.build, r.time]) {
    assert.ok(body.includes(part), `missing ${part}`);
  }
  assert.equal(reportTitle(r), '[Typo] p. 5: “The heat hung like sticky, sickeningly sweet…”');
  const plain = reportBody(r, { markdown: false });
  assert.ok(!plain.includes('**'));
  assert.ok(plain.includes(r.source.url));
});

test('GitHub address fits the limit and says what it trimmed', () => {
  const small = githubIssueUrl('https://github.com/o/r', report());
  assert.equal(small.quoteTrimmed, false);
  const params = new URL(small.url).searchParams;
  assert.equal(params.get('labels'), 'typo');
  assert.ok(params.get('body').includes('Should be "wheezily".'));

  const big = githubIssueUrl('https://github.com/o/r', report({ quote: longUk, lang: 'uk' }));
  assert.ok(big.url.length <= LIMITS.github, String(big.url.length));
  assert.equal(big.quoteTrimmed, true);
  assert.equal(big.commentTrimmed, false);
  const body = new URL(big.url).searchParams.get('body');
  assert.ok(body.includes('[…]'));
  assert.ok(body.includes('Should be "wheezily".'));
});

test('email address fits the tighter limit, trimming the comment last', () => {
  const r = report({ quote: longUk, lang: 'uk', comment: 'Довгий коментар. '.repeat(200) });
  const { url, quoteTrimmed, commentTrimmed } = mailtoUrl('someone@example.org', r);
  assert.ok(url.length <= LIMITS.email, String(url.length));
  assert.ok(quoteTrimmed && commentTrimmed);
  assert.ok(url.startsWith('mailto:someone@example.org?subject='));
  assert.ok(url.includes('%0D%0A'), 'line breaks are CRLF');
  assert.ok(!url.includes('+'), 'spaces are %20, not +');
});

test('a long Ukrainian selection still yields an email address within the limit', () => {
  const r = report({ quote: longUk, lang: 'uk', comment: '' });
  // The deep link carries Cyrillic anchors, encoded once in the link and again in the mailto body.
  r.link = deepLink({ origin: 'https://vredchenko.github.io', base: '/dance-of-the-fool/', section: '05', page: 55, lang: 'uk', quote: longUk });
  const { url } = mailtoUrl('someone@example.org', r);
  assert.ok(url.length <= LIMITS.email, String(url.length));
  assert.ok(decodeURIComponent(url).includes(r.link), 'deep link survives intact');
});

test('other has no GitHub label', () => {
  const { url } = githubIssueUrl('https://github.com/o/r', report({ type: 'other' }));
  assert.equal(new URL(url).searchParams.get('labels'), null);
});
