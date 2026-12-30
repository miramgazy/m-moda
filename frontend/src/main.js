import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { setZXingModuleOverrides } from 'vue-qrcode-reader'

import App from './App.vue'
import router from './router'
import './style.css'

// Serve zxing_reader.wasm locally from /zxing_reader.wasm instead of external CDN
setZXingModuleOverrides({
  locateFile: (filePath, prefix) =>
    filePath.endsWith('.wasm') ? `/${filePath}` : prefix + filePath,
})

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
