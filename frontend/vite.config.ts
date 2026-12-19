import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const backend = process.env.ACADEMY_BACKEND || 'http://127.0.0.1:8765'

export default defineConfig({
  base: '/next/',
  plugins: [vue()],
  build: { outDir: '../dist/next', emptyOutDir: true },
  server: {
    host: '127.0.0.1',
    proxy: {
      // Legacy links, login, assets and API requests share the browser origin.
      '^/(?!next(?:/|$))': { target: backend, changeOrigin: false },
    },
  },
})
