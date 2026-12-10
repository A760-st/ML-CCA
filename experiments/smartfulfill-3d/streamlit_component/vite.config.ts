import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))

export default defineConfig({
  root,
  plugins: [react()],
  base: './',
  build: {
    outDir: fileURLToPath(new URL('../../../components/warehouse_3d/frontend/build', import.meta.url)),
    emptyOutDir: true,
    assetsDir: 'assets',
  },
})
