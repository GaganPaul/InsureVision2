import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  if (mode === 'production') {
    let apiUrl
    try {
      apiUrl = new URL(env.VITE_API_BASE_URL)
    } catch {
      throw new Error('Set VITE_API_BASE_URL to the deployed backend URL ending in /api/v1.')
    }
    if (apiUrl.protocol !== 'https:' || apiUrl.pathname.replace(/\/$/, '') !== '/api/v1') {
      throw new Error('VITE_API_BASE_URL must use HTTPS and end in /api/v1.')
    }
  }

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  }
})
