// Full-text search indexes, emitted as static files: search-en.json and
// search-uk.json. The header fetches one the first time a reader searches, and
// only the language the query is written in (a Cyrillic query needs only the
// Ukrainian index, anything else only the English one), so reading pages never
// carry the text of the book and a first search downloads about half as much.
import { readingOrder, type PageSegment } from '../lib/book';

export type SearchLang = 'en' | 'uk';

/** One page segment of one reading stop, in reading order. */
export interface SearchEntry {
  s: string; // stop slug, e.g. part-1/chapter-3
  l: string; // stop label, e.g. "Part 1, Chapter 3"
  p: number; // source page number (the #page-N anchor on that stop's page)
  t: string; // plain text
}

export function getStaticPaths() {
  return [{ params: { lang: 'en' } }, { params: { lang: 'uk' } }];
}

const collapse = (text: string) => text.replace(/\s+/g, ' ').trim();

const ENTITIES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" };
const stripHtml = (html: string) =>
  html.replace(/<[^>]*>/g, ' ').replace(/&(amp|lt|gt|quot|#39);/g, (_, e) => ENTITIES[e]);

// English as the reader shows it in its default (English-only) view: blocks
// for every view plus those for English-only, which join paragraphs across page
// seams. Taken from the rendered blocks rather than english_text, which keeps
// each page's own Markdown and so cuts paragraphs at the page edge.
const english = (page: PageSegment) =>
  collapse(
    page.blocks
      .filter((b) => b.show.length === 0 || b.show.includes('en'))
      .map((b) => stripHtml(b.html))
      .join(' ')
  );

const ukrainian = (page: PageSegment) => collapse(page.ukrainian_text || '');

export function GET({ params }: { params: { lang: SearchLang } }) {
  const text = params.lang === 'uk' ? ukrainian : english;
  const entries: SearchEntry[] = readingOrder.flatMap((stop) =>
    stop.pages
      .map((page) => ({ s: stop.slug, l: stop.label, p: page.page_number, t: text(page) }))
      .filter((e) => e.t)
  );
  return new Response(JSON.stringify(entries), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
