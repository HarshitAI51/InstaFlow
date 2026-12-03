/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        dark: {
          950: '#07090E',
          900: '#0D1117',
          850: '#121721',
          800: '#161D2A',
          700: '#222B3D',
          600: '#323E56'
        },
        brand: {
          500: '#6366F1',
          600: '#4F46E5',
          700: '#4338CA'
        }
      }
    },
  },
  plugins: [],
}
