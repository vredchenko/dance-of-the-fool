# Translation Proofreading Web UI

Static website for proofreading the Ukrainian-to-English translation of "Танець недоумка" (The Dance of the Fool) by Ілларіон Павлюк.

## Features

- **Side-by-side view**: Ukrainian source and English translation in parallel columns
- **Translator's notes**: Off by default; when turned on (settings), each note follows the paragraph it refers to
- **Dark mode**: Toggle with 'D' key or the moon/sun icon
- **Book structure**: contents by part and chapter, one page per chapter
- **Keyboard navigation**: Use arrow keys to move between chapters
- **Responsive design**: Works on desktop, tablet, and mobile
- **Static generation**: Fast loading, works offline, easy to deploy
- **Select-to-comment**: Select text, press *Comment*, and open a pre-filled GitHub issue or copy the report (see below)

## Development

### Prerequisites

- Node.js 22.23.4+ (for Astro 7)
- Python 3.11+ (for data aggregation script)

### Setup

```bash
# Install dependencies
cd webui
npm install

# Build data from translation files (runs automatically with dev/build)
npm run prebuild

# Start development server
npm run dev
# → Opens http://localhost:4321

# Build for production
npm run build
# → Outputs to dist/

# Preview production build
npm run preview
```

### Reader feedback

`src/components/Feedback.astro`, mounted by `ReadingPage.astro`, with the report
logic in `src/lib/feedback.js` (tested by `npm test`). Selecting text in a
reading column shows a *Comment* button: next to the selection with a mouse,
docked above the bottom bar on touch screens. The form opens a pre-filled
GitHub issue (`repo.newIssue` in `src/config/links.ts`) or copies the report;
it points readers who are unsure to the Corrections category in Discussions.
Nothing is sent from the page itself, and there is no email route by design.

Each report carries the quote, the chapter and source page, a link back to the
passage, the source file and line range, the reading mode, theme, text size and
viewport, the site version and commit, and the time. Long quotes are trimmed in
the middle to keep the issue address under GitHub's limit (about 8 KB); *Copy*
is never trimmed. The source page comes from the page references in the text,
so a paragraph that crosses a page seam is reported from the page it starts on.

The link back has the form `part-1/chapter-8/?hl=<start>&hl_end=<end>&lang=uk#page-57`.
Opening it highlights the passage, switching to side by side for Ukrainian
quotes (without changing the saved reading mode), and says so if the text has
since changed.

### Data Pipeline

The build process:

1. **Python script** (`tools/build-webui-data.py`) reads:
   - `original_chunk_*.md` (39 files) - Ukrainian source text
   - `translation_chunk_*.md` (39 files) - English translations
   - `translation_chunk_*_uncertainty.md` (39 files) - Translation notes

2. **Organises** them into front matter, parts, chapters and the closing disclaimer (from the
   markup described in `tools/README.md`) and writes `src/data/translation-data.json`

3. **Astro** generates static HTML from the data

### Project Structure

```
webui/
├── public/              # Static assets
│   ├── book-cover.png     # Share card and PDF/EPUB source; pages use WebP copies built from it
│   └── favicon.svg
├── src/
│   ├── components/      # Reusable components
│   │   ├── Header.astro
│   │   ├── ReadingPage.astro      # Shell for the opening pages, each chapter, the disclaimer
│   │   ├── PageSpread.astro
│   │   ├── Feedback.astro         # Select-to-comment (see Reader feedback)
│   │   ├── TranslatorNotes.astro
│   │   └── Redirect.astro         # Sends retired addresses to chapters
│   ├── layouts/
│   │   └── BaseLayout.astro
│   ├── lib/
│   │   ├── book.ts                # Parts, chapters, reading order
│   │   ├── feedback.js            # Feedback reports, deep links (+ feedback.test.js)
│   │   └── resolve.ts             # Page number / old URL → chapter (client side)
│   ├── pages/
│   │   ├── index.astro            # Landing page and contents
│   │   ├── opening.astro          # Annotation and dedication
│   │   ├── part-[part]/
│   │   │   └── chapter-[chapter].astro  # One page per chapter
│   │   ├── disclaimer.astro       # The author's afterword
│   │   ├── search-[lang].json.ts  # Search indexes (en, uk), fetched on first search
│   │   ├── book.astro             # Old address: redirects to a chapter
│   │   └── chunk/[id].astro       # Old addresses: redirect to a chapter
│   ├── data/
│   │   └── translation-data.json  # Generated
│   └── styles/
│       ├── fonts.css              # Self-hosted fonts (@fontsource), Latin + Cyrillic
│       └── global.css
├── package.json
├── astro.config.mjs
└── tailwind.config.mjs
```

## Keyboard Shortcuts

- **D** - Toggle dark mode
- **← →** - Previous / next chapter (on chapter pages)
- **?** - Show shortcuts help (in console)

## Deployment

### GitHub Pages

1. Update `astro.config.mjs` with your repo name
2. Push to GitHub
3. Enable GitHub Pages in repo settings
4. Set up GitHub Actions workflow (see WEBUI_DEVPLAN.md)

### Netlify/Vercel

1. Connect your Git repo
2. Build command: `npm run build`
3. Publish directory: `dist`
4. Done! Auto-deploys on push

## License

Same as parent project.
