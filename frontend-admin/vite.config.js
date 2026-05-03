import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  base: '/admin/',
  server: {
    proxy: {
      '/api': {
        target: 'http://112.126.81.240:8000',
        changeOrigin: true
      },
      '/uploads': {
        target: 'http://112.126.81.240:8000',
        changeOrigin: true
      }
    }
  }
})
