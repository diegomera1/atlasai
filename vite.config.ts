import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
export default defineConfig({
  root: 'web',
  plugins: [react()],
  build: { assetsInlineLimit: 0 },
  test: { root: process.cwd(), include: ['worker/**/*.test.ts', 'web/src/**/*.test.ts'] },
})
