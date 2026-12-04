import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
      '/energy': 'http://localhost:8000',
      '/business': 'http://localhost:8000',
      '/bill-detective': 'http://localhost:8000',
      '/static': 'http://localhost:8000',
      '/tariff': 'http://localhost:8000',
      '/bill': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/optimization': 'http://localhost:8000',
      '/advisor': 'http://localhost:8000',
    },
  }
})
