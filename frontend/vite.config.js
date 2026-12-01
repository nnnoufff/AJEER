import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@fixtures': path.resolve(__dirname, '../contracts/fixtures') },
  },
  server: { fs: { allow: ['..'] } },
})
