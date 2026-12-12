// Client-side helpers for turning a page number or an old URL into a chapter
// page. Pages that need them render <BookIndex />, which embeds the data.

export interface BookIndex {
  base: string;
  /** [page number, slug] for the first place each page appears, in page order. */
  pages: [number, string][];
  labels: Record<string, string>;
}

export function readBookIndex(): BookIndex | null {
  const el = document.getElementById('book-index');
  if (!el) return null;
  try {
    return JSON.parse(el.textContent || 'null');
  } catch {
    return null;
  }
}

export function chapterUrl(index: BookIndex, slug: string, page?: number): string {
  return `${index.base}${slug}/${page ? `#page-${page}` : ''}`;
}

/** The chapter that holds a page (or the nearest page before it that exists). */
export function locatePage(index: BookIndex, page: number): { slug: string; page: number } | null {
  let hit: { slug: string; page: number } | null = null;
  for (const [p, slug] of index.pages) {
    if (p > page) break;
    hit = { slug, page: p };
  }
  if (!hit && index.pages.length) hit = { slug: index.pages[0][1], page: index.pages[0][0] };
  return hit;
}

/** The slug of a reading page from its path, if the path is one. */
export function slugFromPath(index: BookIndex, path: string): string | null {
  const rel = path.startsWith(index.base) ? path.slice(index.base.length) : path;
  const slug = rel.replace(/^\/+|\/+$/g, '').replace(/\/index\.html$/, '');
  return slug in index.labels ? slug : null;
}

export function pageFromHash(hash: string): number | null {
  const m = /^#page-(\d+)$/.exec(hash);
  return m ? parseInt(m[1], 10) : null;
}
