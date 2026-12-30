<template>
  <div class="scanner-box">
    <QrcodeStream
      :key="cameraSessionKey"
      :constraints="cameraConstraints"
      :torch="torchActive"
      :formats="barcodeFormats"
      :paused="paused"
      @detect="onDetect"
      @camera-on="onCameraOn"
      @error="onError"
    />

    <div class="scanner-overlay" aria-hidden="true">
      <div class="scan-window" :class="{ wide: wideFrame }">
        <span class="corner corner-tl" />
        <span class="corner corner-tr" />
        <span class="corner corner-bl" />
        <span class="corner corner-br" />
        <span v-if="!paused" class="scan-line" />
      </div>
      <p class="scan-hint">{{ hint }}</p>
    </div>

    <div class="camera-controls">
      <button type="button" class="ctrl-btn" @click="requestRefocus">
        🎯 Фокус
      </button>
      <button
        type="button"
        class="ctrl-btn"
        :class="{ active: torchActive }"
        :disabled="!torchSupported"
        @click="toggleTorch"
      >
        {{ torchSupported ? (torchActive ? '🔦 Выкл' : '🔦 Вспышка') : '🔦 Нет' }}
      </button>
    </div>

    <div v-if="loading" class="status-pill">
      Запуск камеры…
    </div>

    <div v-else-if="cameraError" class="error-box">
      <div class="error-title">Нет доступа к камере</div>
      <div class="error-desc">{{ cameraError }}</div>
      <button type="button" class="retry-btn" @click="requestRefocus">
        Повторить
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { QrcodeStream } from 'vue-qrcode-reader'

import { useTelegramWebApp } from '../composables/useTelegramWebApp'

const props = withDefaults(
  defineProps<{
    hint: string
    paused?: boolean
    wideFrame?: boolean
  }>(),
  {
    paused: false,
    wideFrame: false,
  },
)

const emit = defineEmits<{
  (event: 'detect', value: string): void
}>()

const { hapticImpact } = useTelegramWebApp()

const loading = ref(true)
const cameraError = ref('')
const torchActive = ref(false)
const torchSupported = ref(false)
const cameraSessionKey = ref(0)

const barcodeFormats = [
  'qr_code',
  'code_128',
  'code_39',
  'code_93',
  'ean_13',
  'ean_8',
  'upc_a',
  'upc_e',
  'data_matrix',
  'itf',
  'codabar',
] as const

const cameraConstraints = computed<MediaTrackConstraints>(() => ({
  facingMode: 'environment',
  width: { ideal: 1280 },
  height: { ideal: 720 },
  advanced: [
    { focusMode: 'continuous' },
    { focusMode: 'auto' },
  ] as unknown as MediaTrackConstraintSet[],
}))

let lastValue = ''
let lastTime = 0

function onCameraOn(capabilities: Partial<MediaTrackCapabilities> & { torch?: boolean }) {
  loading.value = false
  cameraError.value = ''
  try {
    torchSupported.value = Boolean(capabilities?.torch)
    if (!torchSupported.value) {
      torchActive.value = false
    }
  } catch {
    torchSupported.value = false
    torchActive.value = false
  }
}

function onError(err: Error) {
  loading.value = false
  if (err.name === 'NotAllowedError') {
    cameraError.value = 'Разрешите доступ к камере в настройках Telegram / браузера или введите код вручную.'
  } else if (err.name === 'NotFoundError') {
    cameraError.value = 'Камера не найдена на устройстве. Воспользуйтесь ручным вводом.'
  } else if (err.name === 'NotReadableError') {
    cameraError.value = 'Камера занята другим приложением.'
  } else {
    cameraError.value = err.message || 'Не удалось запустить камеру.'
  }
}

function toggleTorch() {
  if (!torchSupported.value) return
  torchActive.value = !torchActive.value
  hapticImpact('light')
}

function requestRefocus() {
  loading.value = true
  cameraError.value = ''
  torchActive.value = false
  cameraSessionKey.value += 1
  hapticImpact('light')
}

function onDetect(detectedCodes: Array<{ rawValue?: string }>) {
  if (props.paused || !detectedCodes?.length) return
  const raw = (detectedCodes[0]?.rawValue || '').trim()
  if (raw.length < 4) return

  // Debounce identical rapid scans within 1.5s
  const now = Date.now()
  if (raw === lastValue && now - lastTime < 1500) {
    return
  }
  lastValue = raw
  lastTime = now

  hapticImpact('heavy')
  emit('detect', raw)
}
</script>

<style scoped>
.scanner-box {
  position: relative;
  width: 100%;
  flex: 1;
  min-height: 290px;
  border-radius: 20px;
  overflow: hidden;
  background: #09090b;
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.scanner-box :deep(video) {
  width: 100%;
  height: 100%;
  object-fit: cover;
  position: absolute;
  inset: 0;
}

.scanner-overlay {
  position: absolute;
  inset: 0;
  z-index: 10;
  pointer-events: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 16px;
  background: rgba(0, 0, 0, 0.36);
}

.scan-window {
  position: relative;
  width: min(68vw, 240px);
  aspect-ratio: 1 / 1;
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  overflow: hidden;
}

.scan-window.wide {
  width: min(84vw, 320px);
  aspect-ratio: 2.1 / 1;
}

.corner {
  position: absolute;
  width: 28px;
  height: 28px;
  border-color: #4ade80;
  border-style: solid;
  border-width: 0;
}

.corner-tl {
  top: 0;
  left: 0;
  border-top-width: 4px;
  border-left-width: 4px;
  border-top-left-radius: 12px;
}

.corner-tr {
  top: 0;
  right: 0;
  border-top-width: 4px;
  border-right-width: 4px;
  border-top-right-radius: 12px;
}

.corner-bl {
  bottom: 0;
  left: 0;
  border-bottom-width: 4px;
  border-left-width: 4px;
  border-bottom-left-radius: 12px;
}

.corner-br {
  right: 0;
  bottom: 0;
  border-right-width: 4px;
  border-bottom-width: 4px;
  border-bottom-right-radius: 12px;
}

.scan-line {
  position: absolute;
  left: 6%;
  width: 88%;
  height: 2px;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(74, 222, 128, 0), rgba(74, 222, 128, 0.95), rgba(74, 222, 128, 0));
  animation: scan-move 2s ease-in-out infinite;
}

.scan-hint {
  margin: 0;
  padding: 6px 12px;
  border-radius: 10px;
  background: rgba(0, 0, 0, 0.58);
  color: #fff;
  font-size: 13px;
  line-height: 1.35;
  text-align: center;
  backdrop-filter: blur(4px);
}

.camera-controls {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 20;
  display: flex;
  gap: 8px;
}

.ctrl-btn {
  border: 1px solid rgba(255, 255, 255, 0.28);
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  padding: 8px 12px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  backdrop-filter: blur(4px);
}

.ctrl-btn.active {
  background: rgba(234, 179, 8, 0.85);
  color: #111;
  border-color: rgba(234, 179, 8, 1);
}

.ctrl-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.status-pill {
  position: absolute;
  bottom: 14px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 20;
  padding: 7px 14px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.72);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}

.error-box {
  position: absolute;
  inset: 0;
  z-index: 30;
  background: rgba(9, 9, 11, 0.92);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 20px;
  text-align: center;
  gap: 10px;
}

.error-title {
  font-size: 15px;
  font-weight: 700;
  color: #f87171;
}

.error-desc {
  font-size: 13px;
  color: #d4d4d8;
  max-width: 280px;
  line-height: 1.4;
}

.retry-btn {
  margin-top: 4px;
  padding: 10px 18px;
  border-radius: 12px;
  border: none;
  background: #2563eb;
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}

@keyframes scan-move {
  0% {
    top: 8%;
    opacity: 0.45;
  }
  50% {
    top: calc(100% - 10%);
    opacity: 1;
  }
  100% {
    top: 8%;
    opacity: 0.45;
  }
}
</style>
