import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // 실시간 PDF·export API (scripts/dashboard_api.py, uvicorn :8000)
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } },
  },
  preview: {
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } },
  },
})
