// Tailwind 3 runs as a plain PostCSS plugin: the @astrojs/tailwind integration
// that used to wire it up stops at Astro 5. src/styles/global.css carries the
// @tailwind directives, so nothing else is injected.
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
