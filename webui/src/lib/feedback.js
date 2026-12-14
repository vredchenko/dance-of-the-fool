// Reader feedback: the report, the deep link back to the passage, and the
// pre-filled GitHub issue that carries it. No DOM access here, so `npm test`
// can run it under plain Node.

/** @typedef {'translation' | 'typo' | 'other'} FeedbackType */

/**
 * @typedef {object} Report
 * @property {FeedbackType} type
 * @property {string} comment
 * @property {string} quote      The selected text, paragraphs separated by blank lines.
 * @property {'en' | 'uk'} lang  Which column the text was selected in.
 * @property {number[]} pages    First and last source page of the selection.
 * @property {string} chapter    e.g. "Part 1, Chapter 8"; empty when unknown.
 * @property {string} link       Deep link that reopens the passage highlighted.
 * @property {{ path: string, lines: string, url: string } | null} source
 * @property {string} reader     Reading mode, theme, text size, viewport.
 * @property {string} build      Site version and commit.
 * @property {string} time       UTC timestamp.
 */

export const TYPES = {
  translation: { label: 'Translation', githubLabel: 'translation' },
  typo: { label: 'Typo', githubLabel: 'typo' },
  other: { label: 'Other', githubLabel: '' },
};

export const LIMITS = {
  // Total length of the issue address. GitHub starts refusing long ones a
  // little past 8 KB.
  github: 6000,
  // Below this many characters a trimmed quote stops being useful.
  minQuote: 60,
  // Quotes up to this length go into the deep link whole; longer ones as a
  // start and an end anchor. Kept short: the link sits inside the issue
  // address, so it is encoded twice and a Cyrillic letter costs 18 characters.
  wholeAnchor: 64,
  anchor: 32,
  titleQuote: 48,
};

const ELLIPSIS = ' […] ';

/** Collapse runs of whitespace to one space. */
export function squash(text) {
  return text.replace(/\s+/g, ' ').trim();
}

/**
 * Tidy selected text: single spaces inside lines, at most one blank line
 * between paragraphs.
 */
export function normaliseQuote(text) {
  return text
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map((line) => line.replace(/[ \t ]+/g, ' ').trim())
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/**
 * Shorten text to at most `max` characters by cutting out the middle, at word
 * boundaries where possible: "The heat hung like […] the lungs."
 */
export function trimMiddle(text, max) {
  if (text.length <= max) return text;
  const room = Math.max(0, max - ELLIPSIS.length);
  let head = text.slice(0, Math.ceil(room * 0.6));
  let tail = text.slice(text.length - Math.floor(room * 0.4));
  const headCut = head.search(/\s\S*$/);
  if (headCut > head.length * 0.6) head = head.slice(0, headCut);
  const tailCut = tail.search(/\s/);
  if (tailCut >= 0 && tailCut < tail.length * 0.4) tail = tail.slice(tailCut + 1);
  return head.trimEnd() + ELLIPSIS + tail.trimStart();
}

/** Shorten text to at most `max` characters by cutting the end. */
export function trimEnd(text, max) {
  if (text.length <= max) return text;
  if (max <= 1) return '…';
  let cut = text.slice(0, max - 1);
  const space = cut.search(/\s\S*$/);
  if (space > cut.length * 0.7) cut = cut.slice(0, space);
  return cut.trimEnd() + '…';
}

/**
 * The text the deep link looks for: the whole quote when it is short,
 * otherwise its first and last few words.
 * @returns {{ start: string, end?: string }}
 */
export function anchorsFor(quote, limits = LIMITS) {
  const flat = squash(quote);
  if (flat.length <= limits.wholeAnchor) return { start: flat };
  const words = flat.split(' ');
  let start = '';
  for (const w of words) {
    if (start && start.length + w.length + 1 > limits.anchor) break;
    start = start ? `${start} ${w}` : w;
  }
  let end = '';
  for (const w of [...words].reverse()) {
    if (end && end.length + w.length + 1 > limits.anchor) break;
    end = end ? `${w} ${end}` : w;
  }
  // One very long "word" (no spaces): fall back to plain slices.
  if (start.length > limits.anchor * 2) start = flat.slice(0, limits.anchor);
  if (end.length > limits.anchor * 2) end = flat.slice(-limits.anchor);
  return { start, end };
}

/**
 * Address that reopens the reader at a passage, highlighted:
 * {origin}{base}part-1/chapter-8/?hl=…&hl_end=…&lang=uk#page-57
 */
export function deepLink({ origin, base, slug, page, lang, quote }) {
  const url = new URL(`${base}${slug}/`, origin);
  const { start, end } = anchorsFor(quote);
  url.searchParams.set('hl', start);
  if (end) url.searchParams.set('hl_end', end);
  if (lang === 'uk') url.searchParams.set('lang', 'uk');
  url.hash = `page-${page}`;
  return url.href;
}

/**
 * Find a passage in a run of text segments (the text nodes of a column, in
 * order), ignoring whitespace, which differs between the page and the report.
 * Returns segment indexes and offsets for a Range, or null.
 * @param {string[]} segments
 * @param {string} start
 * @param {string} [end]
 */
export function locate(segments, start, end) {
  const map = []; // [segment, offset] of each non-whitespace character
  let flat = '';
  segments.forEach((text, si) => {
    for (let i = 0; i < text.length; i++) {
      if (!/\s/.test(text[i])) {
        flat += text[i];
        map.push([si, i]);
      }
    }
  });
  const a = start.replace(/\s+/g, '');
  if (!a) return null;
  const from = flat.indexOf(a);
  if (from < 0) return null;
  let last = from + a.length - 1;
  let complete = true;
  if (end) {
    const b = end.replace(/\s+/g, '');
    const at = b ? flat.indexOf(b, from + a.length) : -1;
    if (at >= 0) last = at + b.length - 1;
    else complete = false;
  }
  return {
    start: { segment: map[from][0], offset: map[from][1] },
    end: { segment: map[last][0], offset: map[last][1] + 1 },
    complete,
  };
}

function pagesLabel(pages) {
  const [a, b] = pages;
  return b && b !== a ? `pages ${a}–${b}` : `page ${a}`;
}

function quoteBlock(quote) {
  return quote
    .split('\n')
    .map((line) => (line ? `> ${line}` : '>'))
    .join('\n');
}

/** Issue title: "[Typo] p. 57: “The heat hung like…”" */
export function reportTitle(report) {
  const words = trimEnd(squash(report.quote), LIMITS.titleQuote);
  return `[${TYPES[report.type].label}] p. ${report.pages[0]}: “${words}”`;
}

/**
 * The report body, in Markdown.
 * @param {Report} report
 * @param {{ quote?: string, comment?: string }} [options]
 *   quote and comment override the report's own (used when trimming to fit).
 */
export function reportBody(report, { quote = report.quote, comment = report.comment } = {}) {
  const language = report.lang === 'uk' ? 'Ukrainian original' : 'English';
  const where = [report.chapter, pagesLabel(report.pages)].filter(Boolean).join(' · ');
  const out = [
    `**Type:** ${TYPES[report.type].label}`,
    '',
    '**Comment:**',
    comment.trim() || '_No comment; the passage itself is the report._',
    '',
    `**Passage** (${language}):`,
    quoteBlock(quote),
    '',
    `- Where: ${where}`,
    `- Open in the reader: [open the passage](${report.link})`,
  ];
  if (report.source) {
    const { path, lines, url } = report.source;
    const range = lines ? `, lines ${lines.replace('-', '–')}` : '';
    out.push(`- Source: [\`${path}\`${range}](${url})`);
  }
  out.push(`- Settings: ${report.reader}`);
  out.push(`- Site: ${report.build} · ${report.time}`);
  return out.join('\n');
}

/** Full report for the clipboard: title on top, nothing trimmed. */
export function reportText(report) {
  return `${reportTitle(report)}\n\n${reportBody(report)}\n`;
}

/**
 * Shrink a report until `build(quote, comment)` returns an address within
 * `budget` characters: first the quote (down to LIMITS.minQuote), then the
 * comment, then the rest of the quote.
 * @param {Report} report
 * @param {(quote: string, comment: string) => string} build
 * @param {number} budget
 * @returns {{ url: string, quoteTrimmed: boolean, commentTrimmed: boolean }}
 */
export function fit(report, build, budget) {
  const { quote, comment } = report;
  const url = build(quote, comment);
  if (url.length <= budget) return { url, quoteTrimmed: false, commentTrimmed: false };

  const largest = (n, make) => {
    // Largest length in [0, n] whose address fits, by binary search.
    let lo = 0;
    let hi = n;
    let best = null;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      const candidate = make(mid);
      if (candidate.length <= budget) {
        best = candidate;
        lo = mid + 1;
      } else {
        hi = mid - 1;
      }
    }
    return best;
  };

  const floor = Math.min(LIMITS.minQuote, quote.length);
  const byQuote = largest(quote.length - floor, (n) => build(trimMiddle(quote, floor + n), comment));
  if (byQuote) return { url: byQuote, quoteTrimmed: true, commentTrimmed: false };

  const shortQuote = trimMiddle(quote, floor);
  const byComment = largest(comment.length, (n) => build(shortQuote, trimEnd(comment, n)));
  if (byComment) return { url: byComment, quoteTrimmed: true, commentTrimmed: comment.length > 0 };

  // Last resort: no comment and as little of the quote as it takes. The deep
  // link still finds the whole passage.
  const bare = largest(floor, (n) => build(trimMiddle(quote, n), ''));
  return { url: bare ?? build('', ''), quoteTrimmed: true, commentTrimmed: comment.length > 0 };
}

/**
 * Pre-filled new issue on GitHub.
 * @param {string} newIssueUrl  The repository's "new issue" address (links.ts: repo.newIssue).
 * @param {Report} report
 */
export function githubIssueUrl(newIssueUrl, report) {
  const label = TYPES[report.type].githubLabel;
  return fit(
    report,
    (quote, comment) => {
      const params = new URLSearchParams({
        title: reportTitle(report),
        body: reportBody(report, { quote, comment }),
      });
      // Applied only when the person filing can label issues; ignored otherwise.
      if (label) params.set('labels', label);
      return `${newIssueUrl}?${params}`;
    },
    LIMITS.github
  );
}
