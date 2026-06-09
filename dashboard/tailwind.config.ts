import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        kbh: {
          DEFAULT: '#1A1A2E',
          dark: '#121220',
          light: '#2d2d4a',
        },
      },
    },
  },
  plugins: [],
}

export default config
