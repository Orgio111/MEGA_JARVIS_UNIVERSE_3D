import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In Docker, VITE_API_HOST=backend is set in docker-compose.yml (resolves via Docker DNS).
// Default to localhost for local development outside Docker.
const API_HOST = process.env.VITE_API_HOST || 'localhost'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': `http://${API_HOST}:8000`,
      '/ws': {
        target: `ws://${API_HOST}:8000`,
        ws: true,
      },
    },
  },
})
