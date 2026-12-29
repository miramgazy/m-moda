/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        serif: ['Playfair Display', 'Georgia', 'serif'],
      },
      colors: {
        brand: {
          50: '#faf7f2',
          100: '#f3ece0',
          200: '#e6d6bd',
          300: '#d5ba92',
          400: '#c19963',
          500: '#b08245',
          600: '#986b38',
          700: '#7c542e',
          800: '#67452a',
          900: '#553a25',
        },
      },
    },
  },
  plugins: [],
}
