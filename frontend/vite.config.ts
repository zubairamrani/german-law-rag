import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Forward API calls to Django, so the browser sees one origin (no CORS setup needed).
    // In Docker the backend is reachable as "backend", locally as localhost.
    proxy: { '/api': process.env.API_URL ?? 'http://localhost:8000' },
    // File events don't cross the Windows -> Docker bind mount; poll instead.
    watch: process.env.VITE_POLL ? { usePolling: true, interval: 500 } : undefined,
  },
})
