/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server forwards /api to the FastAPI backend, so no CORS setup is needed while developing.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    host: true,
    // Lets the free Cloudflare tunnel (share_windows.bat) reach the dev server, for the Google Calendar feed.
    allowedHosts: ['.trycloudflare.com'],
    // changeOrigin stays false so the backend sees the host the browser used (needed for admin.localhost).
    proxy: { '/api': { target: process.env.VITE_API_PROXY ?? 'http://localhost:8000', changeOrigin: false } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test-setup.ts',
    globals: true,
  },
})
