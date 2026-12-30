import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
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
  base: '/scanner/',
  plugins: [copyZxingWasmPlugin(), vue()],
  server: {
    host: '0.0.0.0',
    port: 5174,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
