/** @type {import('tailwindcss').Config} */

// Visual identity (docs/design/IDENTITY.md). Rather than rename classes across
// the components, the scales they already use are remapped: gray runs from bone
// to charcoal, blue becomes ember, and white is the bone of a light-theme card.
// Text pairings in use stay at WCAG AA in both themes: gray-500+ on light
// surfaces, gray-400- on dark ones, blue-600 (light) and blue-400 (dark) for links.
const gray = {
  50: '#FAF6EF',
  100: '#F2ECE1',
  200: '#DDD3C3',
  300: '#C4B9A8',
  400: '#ADA393',
  500: '#6A6157',
  600: '#5A524A',
  700: '#4A4744',
  800: '#33312E',
  900: '#262523',
  950: '#1C1B1A',
};
const ember = {
  50: '#FBEEE6',
  100: '#F6DCCB',
  200: '#EFC0A3',
  300: '#E8A47D',
  400: '#DE8556',
  500: '#C8693A',
  600: '#A3461B',
  700: '#8A3B17',
  800: '#6E3013',
  900: '#52240E',
  950: '#36180A',
};

export default {
  content: ['./src/**/*.{astro,html,js,jsx,md,mdx,svelte,ts,tsx,vue}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        gray,
        blue: ember,
        ember,
        white: gray[50],
        // Page and column backgrounds
        'light-bg': gray[100],
        'light-uk': gray[50],
        'light-en': '#F6F1E8',
        'light-uncertainty': '#FFF3CD',
        'dark-bg': gray[900],
        'dark-uk': gray[800],
        'dark-en': '#2E2C29',
        'dark-uncertainty': '#3D3929',
      },
      fontFamily: {
        display: ['Cormorant', 'Georgia', 'Times New Roman', 'serif'],
        serif: ['Noto Serif', 'Georgia', 'Times New Roman', 'serif'],
        sans: ['Arsenal', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
};
