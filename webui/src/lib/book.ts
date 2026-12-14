// The book's structure, as built by tools/build-webui-data.py: front matter,
// four parts with the numbered chapters of each, and the closing disclaimer.
import data from '../data/translation-data.json';

export interface Note {
  page: number;
  original: string;
  question: string;
  translation: string;
  extra: { label: string; text: string }[];
}

/** One block of English, as tools/book_text.py prepares it for the reader. */
export interface Block {
  tag: string;
  show: string[];
  html: string;
  notes: Note[];
}

/** The part of one source page that belongs to one chapter. */
export interface PageSegment {
  page_number: number;
  english_text: string;
  ukrainian_text: string;
  char_count: number;
  word_count: number;
  blocks: Block[];
  uncertainties: Note[];
  /** Set when this page's Ukrainian is shown with the neighbouring chapter. */
  ukrainian_with?: 'previous' | 'next';
  /** Where the page is written in each language's source file. */
  source?: Record<'en' | 'uk', { chunk: number; lines: [number, number] } | null>;
}

export interface Chapter {
  slug: string;
  part: number;
  number: number;
  start_page: number;
  end_page: number;
  uncertainty_count: number;
  pages: PageSegment[];
}

export interface Part {
  number: number;
  title: string;
  start_page: number;
  end_page: number;
  chapters: Chapter[];
}

/** The pages before Part 1, and the disclaimer after the last chapter. */
export interface FrontMatter {
  slug: string;
  title: string;
  start_page: number;
  end_page: number;
  uncertainty_count: number;
  pages: PageSegment[];
}

/** One stop in reading order: the front matter, a chapter or the disclaimer. */
export interface Stop {
  slug: string;
  label: string;
  pages: PageSegment[];
  chapter?: Chapter;
  part?: Part;
}

export const book = data;
export const parts = data.parts as Part[];
export const frontMatter = data.front_matter as FrontMatter;
export const backMatter = data.back_matter as FrontMatter;
export const chapters: Chapter[] = parts.flatMap((p) => p.chapters);
export const pageIndex = data.page_index as [number, string][];
/** Source file paths by language, with {nn} for the two-digit chunk number. */
export const sources = data.sources as Record<'en' | 'uk', string>;

const base = import.meta.env.BASE_URL;

export const href = (slug: string, page?: number) =>
  `${base}${slug}/${page ? `#page-${page}` : ''}`;
export const contentsHref = `${base}#contents`;

export const chapterLabel = (c: Pick<Chapter, 'part' | 'number'>) =>
  `Part ${c.part}, Chapter ${c.number}`;

export const readingOrder: Stop[] = [
  { slug: frontMatter.slug, label: frontMatter.title, pages: frontMatter.pages },
  ...chapters.map((chapter) => ({
    slug: chapter.slug,
    label: chapterLabel(chapter),
    pages: chapter.pages,
    chapter,
    part: parts[chapter.part - 1],
  })),
  { slug: backMatter.slug, label: backMatter.title, pages: backMatter.pages },
];

export function neighbours(slug: string): { prev?: Stop; next?: Stop } {
  const i = readingOrder.findIndex((s) => s.slug === slug);
  return { prev: readingOrder[i - 1], next: readingOrder[i + 1] };
}

/** Labels by slug, for client scripts that only know a URL. */
export const labelsBySlug: Record<string, string> = Object.fromEntries(
  readingOrder.map((s) => [s.slug, s.label])
);
