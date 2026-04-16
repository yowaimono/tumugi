import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const base = env.VITE_PUBLIC_BASE || '/'

  return {
    base,
    plugins: [vue()],
    server: {
      proxy: {
        '/api': 'http://127.0.0.1:8000',
        '/static': 'http://127.0.0.1:8000',
        '/ws': {
          target: 'http://127.0.0.1:8000',
          ws: true,
        },
      },
    },
  }
})
