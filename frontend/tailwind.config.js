/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        sidebar: {
          DEFAULT: '#101D35',
          active: '#1E3A68',
        },
        brand: {
          DEFAULT: '#2563EB',
          hover: '#1D4ED8',
          subtle: '#EFF4FF',
        },
        canvas: '#F5F7FA',
        surface: '#FFFFFF',
        ink: {
          DEFAULT: '#172B4D',
          secondary: '#64748B',
        },
        rule: '#DCE3ED',
        status: {
          success: '#15803D',
          warning: '#B45309',
          error: '#B91C1C',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'Noto Sans Bengali',
          'Noto Sans Devanagari',
          'sans-serif',
        ],
        mono: ['JetBrains Mono', 'Menlo', 'Monaco', 'Courier New', 'monospace'],
      },
    },
  },
  plugins: [],
};
