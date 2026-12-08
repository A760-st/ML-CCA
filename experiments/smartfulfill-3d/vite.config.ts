import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5174, strictPort: true },
  preview: { host: '127.0.0.1', port: 4174, strictPort: true },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'three-scene': ['three', '@react-three/fiber', '@react-three/drei'],
          'visualizations': ['recharts'],
        },
      },
    },
  },
})
