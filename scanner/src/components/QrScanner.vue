<template>
  <div class="scanner-box">
    <div class="stream-host">
      <QrcodeStream
        v-if="streamMounted"
        :key="cameraSessionKey"
        :constraints="cameraConstraints"
        :torch="torchActive"
        :formats="barcodeFormats"
        :paused="paused"
        @detect="onDetect"
        @camera-on="onCameraOn"
        @error="onError"
      />
    </div>

    <div class="scanner-overlay" aria-hidden="true">
      <div class="scan-window" :class="{ wide: wideFrame }">
        <span class="corner corner-tl" />
        <span class="corner corner-tr" />
        <span class="corner corner-bl" />
        <span class="corner corner-br" />
        <span v-if="!paused && !loading && !cameraError" class="scan-line" />
      </div>
      <p class="scan-hint">{{ hint }}</p>
    </div>

    <div class="camera-controls">
      <button type="button" class="ctrl-btn" @click="restartCamera">
        🎯 Перезапуск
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

    <div v-if="loading && !cameraError" class="loading-overlay">
      <div class="status-pill">Запуск камеры…</div>
      <button
        v-if="showManualStart"
        type="button"
        class="retry-btn"
        @click="restartCamera"
      >
        📷 Нажмите для запуска камеры
      </button>
    </div>

    <div v-else-if="cameraError" class="error-box">
      <div class="error-title">Не удалось запустить камеру</div>
      <div class="error-desc">{{ cameraError }}</div>
      <button type="button" class="retry-btn" @click="restartCamera">
        📷 Запустить камеру снова
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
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

const streamMounted = ref(true)
const loading = ref(true)
const showManualStart = ref(false)
const cameraError = ref('')
const torchActive = ref(false)
const torchSupported = ref(false)
const cameraSessionKey = ref(0)
const useFallbackConstraints = ref(false)
const autoRetried = ref(false)

let slowStartTimer: number | null = null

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

// Standard WebView-safe constraints (no unsupported `advanced: [{ focusMode }]` that stalls iOS/Android WebViews)
const cameraConstraints = computed<MediaTrackConstraints>(() =>
  useFallbackConstraints.value
    ? {}
    : {
        facingMode: { ideal: 'environment' },
      },
)

let lastValue = ''
let lastTime = 0

function armSlowStartHint() {
  clearSlowStartTimer()
  showManualStart.value = false
  slowStartTimer = window.setTimeout(() => {
    if (loading.value && !cameraError.value) {
      showManualStart.value = true
    }
  }, 3500)
}

function clearSlowStartTimer() {
  if (slowStartTimer !== null) {
    window.clearTimeout(slowStartTimer)
    slowStartTimer = null
  }
}

function onCameraOn(capabilities: Partial<MediaTrackCapabilities> & { torch?: boolean }) {
  clearSlowStartTimer()
  loading.value = false
  showManualStart.value = false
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
  clearSlowStartTimer()

  // Automatic 1-time fallback retry if rear camera constraint failed or permission dialog caused a load timeout
  if (
    !autoRetried.value &&
    (err.name === 'OverconstrainedError' ||
      err.name === 'StreamLoadTimeoutError' ||
      err.name === 'AbortError')
  ) {
    autoRetried.value = true
    if (err.name === 'OverconstrainedError') {
      useFallbackConstraints.value = true
    }
    window.setTimeout(() => {
      restartCameraInternal(false)
    }, 350)
    return
  }

  loading.value = false
  showManualStart.value = false

  if (err.name === 'NotAllowedError') {
    cameraError.value =
      'Доступ к камере отклонён. Разрешите камеру для Telegram в настройках телефона или введите код вручную.'
  } else if (err.name === 'NotFoundError') {
    cameraError.value = 'Камера не найдена на устройстве. Воспользуйтесь ручным вводом.'
  } else if (err.name === 'NotReadableError') {
    cameraError.value = 'Камера занята другим приложением. Закройте его и нажмите «Запустить камеру снова».'
  } else if (err.name === 'OverconstrainedError') {
    cameraError.value = 'Камера не поддерживает выбранный режим. Нажмите «Запустить камеру снова».'
  } else if (err.name === 'StreamApiNotSupportedError') {
    cameraError.value = 'Этот браузер не поддерживает потоковую камеру. Воспользуйтесь ручным вводом.'
  } else if (err.name === 'InsecureContextError') {
    cameraError.value = 'Камера работает только по HTTPS.'
  } else {
    cameraError.value = `${err.name || 'Ошибка'}: ${err.message || 'не удалось запустить камеру'}`
  }
}

function toggleTorch() {
  if (!torchSupported.value) return
  torchActive.value = !torchActive.value
  hapticImpact('light')
}

function restartCameraInternal(resetAutoRetry: boolean) {
  if (resetAutoRetry) {
    autoRetried.value = false
  }
  loading.value = true
  cameraError.value = ''
  torchActive.value = false
  streamMounted.value = false
  armSlowStartHint()
  window.setTimeout(() => {
    cameraSessionKey.value += 1
    streamMounted.value = true
  }, 80)
}

function restartCamera() {
  hapticImpact('light')
  // On explicit manual retry after an error, fall back to unconstrained default camera if needed
  if (cameraError.value && !useFallbackConstraints.value) {
    useFallbackConstraints.value = true
  }
  restartCameraInternal(true)
}

function onDetect(detectedCodes: Array<{ rawValue?: string }>) {
  if (props.paused || !detectedCodes?.length) return
  const raw = (detectedCodes[0]?.rawValue || '').trim()
  if (raw.length < 4) return

  const now = Date.now()
  if (raw === lastValue && now - lastTime < 1500) {
    return
  }
  lastValue = raw
  lastTime = now

  hapticImpact('heavy')
  emit('detect', raw)
}

onMounted(() => {
  armSlowStartHint()
})

onBeforeUnmount(() => {
  clearSlowStartTimer()
})
</script>

<style scoped>
.scanner-box {
  position: relative;
  width: 100%;
  height: clamp(320px, 54dvh, 460px);
  flex: none;
  border-radius: 20px;
  overflow: hidden;
  background: #09090b;
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.stream-host {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.stream-host :deep(> div) {
  position: absolute !important;
  inset: 0 !important;
  width: 100% !important;
  height: 100% !important;
}

.stream-host :deep(video) {
  position: absolute !important;
  inset: 0 !important;
  width: 100% !important;
  height: 100% !important;
  object-fit: cover !important;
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
  background: rgba(0, 0, 0, 0.28);
}

.scan-window {
  position: relative;
  width: min(64vw, 220px);
  aspect-ratio: 1 / 1;
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  overflow: hidden;
}

.scan-window.wide {
  width: min(82vw, 310px);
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
  background: rgba(0, 0, 0, 0.58);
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

.loading-overlay {
  position: absolute;
  bottom: 14px;
  left: 14px;
  right: 14px;
  z-index: 25;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.status-pill {
  padding: 7px 14px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.76);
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
  max-width: 290px;
  line-height: 1.4;
}

.retry-btn {
  padding: 11px 18px;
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
