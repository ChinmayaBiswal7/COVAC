/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      colors: {
        covach: {
          accent: '#2563EB',
          accentHover: '#1D4ED8',
          surface: '#FAFAFA',
        },
      },
    },
  },
  plugins: [],
}
