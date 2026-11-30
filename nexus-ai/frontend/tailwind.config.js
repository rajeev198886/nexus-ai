/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: { 950: '#060f24', 900: '#0b1b3a', 800: '#12285a', 700: '#1d3a7a', 100: '#e8ecf7', 50: '#f4f6fc' },
        electric: { DEFAULT: '#2f5bff', 600: '#244be0', 100: '#e1e8ff' },
        violet: { DEFAULT: '#7c3aed', 100: '#ede4ff' },
      },
      fontFamily: { display: ['Sora', 'system-ui', 'sans-serif'], sans: ['Manrope', 'system-ui', 'sans-serif'] },
      boxShadow: { soft: '0 1px 2px rgba(11,27,58,.06), 0 8px 24px -12px rgba(11,27,58,.18)' },
    },
  },
  plugins: [],
}
