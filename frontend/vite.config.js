import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // Utile uniquement en développement local (npm run dev)
  server: { proxy: { '/api': 'http://localhost:5000' } },
})
