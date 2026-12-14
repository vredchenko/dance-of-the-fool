import { defineConfig } from 'astro/config';

// Vite's old default build target, kept so the reader still works where
// docs/WEBUI_SETUP.md says it does (Safari 14+). Vite 8 defaults to Safari
// 16.4, and its CSS minifier then writes media queries in range syntax
// (`width>=1024px`), which older Safari ignores along with the whole rule.
const target = ['edge88', 'firefox78', 'chrome87', 'safari14'];

export default defineConfig({
  site: 'https://vredchenko.github.io',
  // Empty base for local dev; CI sets BASE_PATH=/dance-of-the-fool/ for GitHub Pages.
  base: process.env.BASE_PATH || '/',
  output: 'static',
  // Astro 7 changed the default to "jsx", which drops whitespace between text
  // and inline tags that sit on separate lines ("of\n<em>" renders as "of<em>").
  // true keeps the HTML-aware collapsing the markup was written for.
  compressHTML: true,
  vite: {
    build: { target, cssTarget: target },
  },
});
