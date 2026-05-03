import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import Components from 'unplugin-vue-components/vite'
import { VantResolver } from '@vant/auto-import-resolver'

export default defineConfig({
  plugins: [
    vue(),
    Components({ resolvers: [VantResolver()] })
  ],
  base: '/m/',
  server: {
    proxy: {
      '/api': { target: 'http://112.126.81.240:8000', changeOrigin: true },
      '/uploads': { target: 'http://112.126.81.240:8000', changeOrigin: true }
    }
  }
})
