import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const directory = fileURLToPath(new URL('.', import.meta.url))
  const env = loadEnv(mode, directory, 'DEESTRIDE_')
  return {
    plugins: [vue()],
    build: {
      // Preserve the existing browser and native WebView targets after upgrading Vite.
      target: ['es2020', 'edge88', 'firefox78', 'chrome87', 'safari14']
    },
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url))
      }
    },
    server: {
      port: 3000,
      proxy: {
        '/api': {
          target: env.DEESTRIDE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000'
        }
      }
    }
  }
})
