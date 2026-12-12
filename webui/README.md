# Translation Proofreading Web UI

Static website for proofreading the Ukrainian-to-English translation of "Танець недоумка" (The Dance of the Fool) by Ілларіон Павлюк.

## Features

- **Side-by-side view**: Ukrainian source and English translation in parallel columns
- **Translation notes**: Highlighted uncertainties and translation questions
- **Dark mode**: Toggle with 'D' key or the moon/sun icon
- **Keyboard navigation**: Use arrow keys to move between chunks
- **Responsive design**: Works on desktop, tablet, and mobile
- **Static generation**: Fast loading, works offline, easy to deploy
- **Select-to-comment**: Select text, press *Comment*, and send a pre-filled GitHub issue or email, or copy the report (see below)

## Development

### Prerequisites

- Node.js 18+ (for Astro)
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

`src/components/Feedback.astro`, with the report logic in `src/lib/feedback.js`
(tested by `npm test`). Selecting text in a reading column shows a *Comment*
button: next to the selection with a mouse, at the bottom of the screen on touch
screens. The form opens a pre-filled GitHub issue, a pre-filled email, or copies
the report. Nothing is sent from the page itself.

Each report carries the quote, the chapter, section and source page, a link back
to the passage, the source file and line range, the reading mode, theme, text
size and viewport, the site version and commit, and the time. Long quotes are
trimmed in the middle to keep the addresses within what GitHub (about 8 KB) and
mail apps (2 KB on Windows) accept; *Copy* is never trimmed.

The link back has the form `chunk/05/?hl=<start>&hl_end=<end>&lang=uk#page-57`.
Opening it highlights the passage, switching to side by side for Ukrainian
quotes, and says so if the text has since changed.

The email option appears only when the build has `CONTACT_EMAIL` set (the
workflows read it from the repository variable of the same name). The address
is written into the page reversed and assembled in the browser.

### Data Pipeline

The build process:

1. **Python script** (`scripts/build-webui-data.py`) reads:
   - `chunk_*.json` (39 files) - Ukrainian source text
   - `translation_chunk_*.md` (39 files) - English translations
   - `translation_chunk_*_uncertainty.md` (39 files) - Translation notes

2. **Aggregates** into `src/data/translation-data.json`

3. **Astro** generates static HTML from the data

### Project Structure

```
webui/
├── public/              # Static assets
│   └── favicon.svg
├── src/
│   ├── components/      # Reusable components
│   │   ├── Header.astro
│   │   └── UncertaintyPanel.astro
│   ├── layouts/
│   │   └── BaseLayout.astro
│   ├── pages/
│   │   ├── index.astro       # Homepage
│   │   └── chunk/
│   │       └── [id].astro    # Dynamic chunk pages
│   ├── data/
│   │   └── translation-data.json  # Generated
│   └── styles/
│       └── global.css
├── package.json
├── astro.config.mjs
└── tailwind.config.mjs
```

## Keyboard Shortcuts

- **D** - Toggle dark mode
- **← →** - Navigate between chunks (on chunk pages)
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
