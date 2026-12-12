// Whole-book search index, fetched by the header search on first use so that
// reading pages don't each carry the full text of the book.
import { readingOrder } from '../lib/book';

const plain = (md: string) =>
  md
    .replace(/^#+\s+/gm, '')
    .replace(/\*\*(.+?)\*\*/g, '$1')
    .replace(/\*(.+?)\*/g, '$1');

export function GET() {
  const entries = readingOrder.flatMap((stop) =>
    stop.pages.map((page) => ({
      s: stop.slug,
      l: stop.label,
      p: page.page_number,
      uk: page.ukrainian_text,
      en: plain(page.english_text),
    }))
  );
  return new Response(JSON.stringify(entries), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
