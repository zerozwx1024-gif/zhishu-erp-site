import vue from '@vitejs/plugin-vue'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { defineConfig, loadEnv } from 'vite'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backendTarget =
    env.VITE_BACKEND_PROXY_TARGET || 'http://127.0.0.1:8000'
  const onlineTarget =
    env.VITE_ONLINE_PROXY_TARGET || 'http://127.0.0.1:8013'

  return {
    // Relative assets keep the build portable across GitHub Pages and other
    // static hosts, including direct deployment below the domain root.
    base: './',
    plugins: [
      vue(),
      Components({
        // The application imports Element Plus' complete stylesheet in main.js.
        // Avoid per-component CSS imports so Vitest can load Vue components in Node.
        resolvers: [ElementPlusResolver({ importStyle: false })],
      }),
    ],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '0.0.0.0',
      port: 5173,
      strictPort: true,
      proxy: {
        '/api/online': {
          target: onlineTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api\/online/, '/api'),
        },
        '/api': {
          target: backendTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
