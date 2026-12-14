// Run with `npm test` (plain `node --test`, no extra dependencies).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  LIMITS,
  anchorsFor,
  deepLink,
  githubIssueUrl,
  locate,
  normaliseQuote,
  reportBody,
  reportText,
  reportTitle,
  trimEnd,
  trimMiddle,
} from './feedback.js';

const NEW_ISSUE = 'https://github.com/o/r/issues/new';

const report = (over = {}) => ({
  type: 'typo',
  comment: 'Should be "wheezily".',
  quote: 'The heat hung like sticky, sickeningly sweet marmalade.',
  lang: 'en',
  pages: [5, 5],
  chapter: 'Part 1, Chapter 1',
  link: 'https://example.org/part-1/chapter-1/?hl=The+heat#page-5',
  source: {
    path: 'book/translations/v1/translation_chunk_01.md',
    lines: '46-74',
    url: 'https://github.com/o/r/blob/main/book/translations/v1/translation_chunk_01.md?plain=1#L46-L74',
  },
  reader: 'English only · light theme · text M · 390×844 @3x, touch',
  build: '2.8.0 (abc1234)',
  time: '2026-12-14 15:40 UTC',
  ...over,
});

// Ukrainian text percent-encodes to six characters a letter, so it is the
// case that actually hits the address limit.
const longUk = 'Спека висіла, як липкий, нудотно-солодкий мармелад. '.repeat(60);

test('normaliseQuote keeps paragraphs and drops stray whitespace', () => {
  assert.equal(normaliseQuote('  One  two three \n\n\n\n Four\r\nfive '), 'One two three\n\nFour\nfive');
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

test('deepLink points at the chapter page, the source page and the passage', () => {
  const url = new URL(
    deepLink({
      origin: 'https://x.test',
      base: '/dance-of-the-fool/',
      slug: 'part-1/chapter-8',
      page: 57,
      lang: 'uk',
      quote: 'Слово',
    })
  );
  assert.equal(url.pathname, '/dance-of-the-fool/part-1/chapter-8/');
  assert.equal(url.hash, '#page-57');
  assert.equal(url.searchParams.get('hl'), 'Слово');
  assert.equal(url.searchParams.get('lang'), 'uk');
  assert.equal(url.searchParams.get('hl_end'), null);

  const en = new URL(deepLink({ origin: 'https://x.test', base: '/', slug: 'opening', page: 3, lang: 'en', quote: longUk }));
  assert.equal(en.pathname, '/opening/');
  assert.equal(en.searchParams.get('lang'), null);
  assert.ok(en.searchParams.get('hl_end'));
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
  const body = reportBody(r);
  for (const part of [r.comment, `> ${r.quote}`, r.chapter, 'page 5', r.link, r.source.path, 'lines 46–74', r.source.url, r.reader, r.build, r.time]) {
    assert.ok(body.includes(part), `missing ${part}`);
  }
  assert.equal(reportTitle(r), '[Typo] p. 5: “The heat hung like sticky, sickeningly sweet…”');
  assert.ok(reportText(r).startsWith(`${reportTitle(r)}\n\n**Type:** Typo`));
  assert.ok(reportBody(report({ pages: [57, 58] })).includes('pages 57–58'));
  assert.ok(reportBody(report({ comment: ' ' })).includes('No comment'));
});

test('GitHub address fits the limit and says what it trimmed', () => {
  const small = githubIssueUrl(NEW_ISSUE, report());
  assert.equal(small.quoteTrimmed, false);
  assert.ok(small.url.startsWith(`${NEW_ISSUE}?`));
  const params = new URL(small.url).searchParams;
  assert.equal(params.get('labels'), 'typo');
  assert.ok(params.get('body').includes('Should be "wheezily".'));

  const big = githubIssueUrl(NEW_ISSUE, report({ quote: longUk, lang: 'uk' }));
  assert.ok(big.url.length <= LIMITS.github, String(big.url.length));
  assert.equal(big.quoteTrimmed, true);
  assert.equal(big.commentTrimmed, false);
  const body = new URL(big.url).searchParams.get('body');
  assert.ok(body.includes('[…]'));
  assert.ok(body.includes('Should be "wheezily".'));
});

test('a long comment is trimmed last, and the deep link always survives', () => {
  const r = report({ quote: longUk, lang: 'uk', comment: 'Довгий коментар. '.repeat(400) });
  r.link = deepLink({
    origin: 'https://vredchenko.github.io',
    base: '/dance-of-the-fool/',
    slug: 'part-2/chapter-14',
    page: 150,
    lang: 'uk',
    quote: longUk,
  });
  const { url, quoteTrimmed, commentTrimmed } = githubIssueUrl(NEW_ISSUE, r);
  assert.ok(url.length <= LIMITS.github, String(url.length));
  assert.ok(quoteTrimmed && commentTrimmed);
  assert.ok(new URL(url).searchParams.get('body').includes(r.link), 'deep link intact');
});

test('other has no GitHub label', () => {
  const { url } = githubIssueUrl(NEW_ISSUE, report({ type: 'other' }));
  assert.equal(new URL(url).searchParams.get('labels'), null);
});
