import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const rootDir = path.dirname(fileURLToPath(import.meta.url))

// Build lands in web/dist. Docker (or scripts/assemble-frontend.sh) copies it
// onto the Python PUBLIC path (repo dist/) for production strangler cutover.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(rootDir, 'src'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // Local Vite → academy container/process for API + login assets.
      '/api': 'http://127.0.0.1:8765',
      '/login': 'http://127.0.0.1:8765',
      '/logout': 'http://127.0.0.1:8765',
      '/auth': 'http://127.0.0.1:8765',
      '/style.css': 'http://127.0.0.1:8765',
      '/login-bg.jpg': 'http://127.0.0.1:8765',
      '/login-panel.jpg': 'http://127.0.0.1:8765',
      '/login-logo': 'http://127.0.0.1:8765',
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    sourcemap: true,
  },
})
