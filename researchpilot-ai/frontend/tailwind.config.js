/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['Space Grotesk', 'Inter', 'Helvetica Neue', 'Helvetica', 'Arial', 'sans-serif'],
        sans: ['Inter', 'Helvetica Neue', 'Helvetica', 'Arial', 'sans-serif'],
        mono: ['IBM Plex Mono', 'ui-monospace', 'monospace'],
      },
      colors: {
        paper: '#F4F2EC',
        surface: '#FFFFFF',
        stone: '#EBE8E0',
        ink: '#171717',
        graphite: '#4A4A46',
        muted: '#858585',
        rule: '#D9D6CE',
        signal: '#E53935',
        forest: '#1E6B47',
        ochre: '#9A6300',
      },
    },
  },
  plugins: [],
};
