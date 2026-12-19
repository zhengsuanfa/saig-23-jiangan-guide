import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: 5123 -> API 8123. Test: VITE_PORT=6123 API_PROXY=http://127.0.0.1:9123
export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ''), ...process.env }
  const port = Number(env.VITE_PORT || 5123)
  const target = env.API_PROXY || 'http://127.0.0.1:8123'
  return {
    plugins: [react()],
    server: { host: '127.0.0.1', port, strictPort: true, proxy: { '/api': { target, changeOrigin: false } } },
    preview: { host: '127.0.0.1', port, strictPort: true, proxy: { '/api': { target, changeOrigin: false } } },
    // VITE_STATIC_DEMO=1: the backend-less online demo (scripts/static_demo/build.sh), built without source maps
    build: { outDir: 'dist', sourcemap: env.VITE_STATIC_DEMO !== '1' },
  }
})
