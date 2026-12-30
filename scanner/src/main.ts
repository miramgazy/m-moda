import { createApp } from 'vue'
import { setZXingModuleOverrides } from 'vue-qrcode-reader'

import './style.css'
import App from './App.vue'

// Serve zxing_reader.wasm locally from /scanner/ instead of external fastly.jsdelivr.net CDN
setZXingModuleOverrides({
  locateFile: (filePath: string, prefix: string) =>
    filePath.endsWith('.wasm') ? `/scanner/${filePath}` : prefix + filePath,
})

createApp(App).mount('#app')
