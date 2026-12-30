import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function copyZxingWasmPlugin() {
  const copyWasm = () => {
    const src = path.resolve(
      __dirname,
      'node_modules/zxing-wasm/dist/reader/zxing_reader.wasm',
    )
    const destDir = path.resolve(__dirname, 'public')
    const dest = path.resolve(destDir, 'zxing_reader.wasm')
    if (fs.existsSync(src)) {
      fs.mkdirSync(destDir, { recursive: true })
      fs.copyFileSync(src, dest)
    }
  }
  return {
    name: 'copy-zxing-wasm',
    buildStart: copyWasm,
    configureServer: copyWasm,
  }
}

export default defineConfig({
  plugins: [copyZxingWasmPlugin(), vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_BACKEND_PROXY || 'http://localhost:8000',
        changeOrigin: true,
      },
      '/media': {
        target: process.env.VITE_BACKEND_PROXY || 'http://localhost:8000',
        changeOrigin: true,
      },
      '/administrator': {
        target: process.env.VITE_BACKEND_PROXY || 'http://localhost:8000',
        changeOrigin: true,
      },
      '/static': {
        target: process.env.VITE_BACKEND_PROXY || 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
