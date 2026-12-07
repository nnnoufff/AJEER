import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@fixtures': path.resolve(__dirname, '../contracts/fixtures') },
  },
  server: {
    fs: { allow: ['..'] },
    // Dev only: /gw -> the gateway on this machine, so the browser calls the same origin (no CORS, no port block).
    // Use with VITE_GATEWAY_URL=/gw in frontend/.env.local.
    proxy: { '/gw': { target: 'http://127.0.0.1:8000', rewrite: (p) => p.replace(/^\/gw/, '') } },
  },
})
