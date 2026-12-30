<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { QrcodeStream } from 'vue-qrcode-reader'
import { Camera, Flashlight, RefreshCw } from 'lucide-vue-next'

const props = defineProps({
  hint: { type: String, default: 'Наведите камеру на QR или штрихкод' },
  wideFrame: { type: Boolean, default: false },
})

const emit = defineEmits(['detect'])

const streamMounted = ref(true)
const loading = ref(true)
const showManualStart = ref(false)
const cameraError = ref('')
const torchActive = ref(false)
const torchSupported = ref(false)
const cameraSessionKey = ref(0)
const useFallbackConstraints = ref(false)
const autoRetried = ref(false)

let slowStartTimer = null
let lastValue = ''
let lastTime = 0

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
]

const cameraConstraints = computed(() =>
  useFallbackConstraints.value
    ? {}
    : {
        facingMode: { ideal: 'environment' },
      },
)

function clearSlowStartTimer() {
  if (slowStartTimer !== null) {
    window.clearTimeout(slowStartTimer)
    slowStartTimer = null
  }
}

function armSlowStartHint() {
  clearSlowStartTimer()
  showManualStart.value = false
  slowStartTimer = window.setTimeout(() => {
    if (loading.value && !cameraError.value) {
      showManualStart.value = true
    }
  }, 3500)
}

function onCameraOn(capabilities) {
  clearSlowStartTimer()
  loading.value = false
  showManualStart.value = false
  cameraError.value = ''
  try {
    torchSupported.value = Boolean(capabilities?.torch)
    if (!torchSupported.value) torchActive.value = false
  } catch {
    torchSupported.value = false
    torchActive.value = false
  }
}

function onError(err) {
  clearSlowStartTimer()
  if (
    !autoRetried.value &&
    (err?.name === 'OverconstrainedError' ||
      err?.name === 'StreamLoadTimeoutError' ||
      err?.name === 'AbortError')
  ) {
    autoRetried.value = true
    if (err.name === 'OverconstrainedError') {
      useFallbackConstraints.value = true
    }
    window.setTimeout(() => restartCameraInternal(false), 350)
    return
  }

  loading.value = false
  showManualStart.value = false

  if (err?.name === 'NotAllowedError') {
    cameraError.value = 'Доступ к камере отклонён. Разрешите камеру в браузере или введите код вручную.'
  } else if (err?.name === 'NotFoundError') {
    cameraError.value = 'Камера не найдена на устройстве.'
  } else if (err?.name === 'NotReadableError') {
    cameraError.value = 'Камера занята другим приложением.'
  } else if (err?.name === 'InsecureContextError') {
    cameraError.value = 'Камера в браузере работает только по HTTPS (или localhost).'
  } else {
    cameraError.value = `${err?.name || 'Ошибка'}: ${err?.message || 'не удалось запустить камеру'}`
  }
}

function restartCameraInternal(resetAutoRetry) {
  if (resetAutoRetry) autoRetried.value = false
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
  if (cameraError.value && !useFallbackConstraints.value) {
    useFallbackConstraints.value = true
  }
  restartCameraInternal(true)
}

function toggleTorch() {
  if (!torchSupported.value) return
  torchActive.value = !torchActive.value
}

function onDetect(detectedCodes) {
  if (!detectedCodes?.length) return
  const raw = String(detectedCodes[0]?.rawValue || '').trim()
  if (raw.length < 4) return

  const now = Date.now()
  if (raw === lastValue && now - lastTime < 1500) return
  lastValue = raw
  lastTime = now

  emit('detect', raw)
}

onMounted(() => {
  armSlowStartHint()
})

onBeforeUnmount(() => {
  clearSlowStartTimer()
})
</script>

<template>
  <div class="browser-scanner-box relative w-full rounded-2xl overflow-hidden bg-stone-950 border border-stone-700/60">
    <div class="stream-host absolute inset-0 w-full h-full">
      <QrcodeStream
        v-if="streamMounted"
        :key="cameraSessionKey"
        :constraints="cameraConstraints"
        :torch="torchActive"
        :formats="barcodeFormats"
        @detect="onDetect"
        @camera-on="onCameraOn"
        @error="onError"
      />
    </div>

    <div
      class="pointer-events-none absolute inset-0 z-10 flex flex-col items-center justify-center gap-3 p-4 bg-black/25"
      aria-hidden="true"
    >
      <div
        class="relative rounded-xl border border-white/30 overflow-hidden"
        :class="wideFrame ? 'w-[82%] max-w-[300px] aspect-[2.2/1]' : 'w-[58%] max-w-[190px] aspect-square'"
      >
        <span class="absolute top-0 left-0 w-6 h-6 border-t-4 border-l-4 border-emerald-400 rounded-tl-lg" />
        <span class="absolute top-0 right-0 w-6 h-6 border-t-4 border-r-4 border-emerald-400 rounded-tr-lg" />
        <span class="absolute bottom-0 left-0 w-6 h-6 border-b-4 border-l-4 border-emerald-400 rounded-bl-lg" />
        <span class="absolute bottom-0 right-0 w-6 h-6 border-b-4 border-r-4 border-emerald-400 rounded-br-lg" />
      </div>
      <p class="px-3 py-1 rounded-lg bg-black/60 text-white text-xs text-center">
        {{ hint }}
      </p>
    </div>

    <div class="absolute top-2.5 right-2.5 z-20 flex items-center gap-1.5">
      <button
        type="button"
        class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-black/60 text-white text-xs font-medium border border-white/25 hover:bg-black/80"
        @click="restartCamera"
      >
        <RefreshCw class="w-3.5 h-3.5" />
        Перезапуск
      </button>
      <button
        v-if="torchSupported"
        type="button"
        class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border"
        :class="
          torchActive
            ? 'bg-amber-400 text-stone-950 border-amber-300'
            : 'bg-black/60 text-white border-white/25 hover:bg-black/80'
        "
        @click="toggleTorch"
      >
        <Flashlight class="w-3.5 h-3.5" />
        {{ torchActive ? 'Выкл' : 'Вспышка' }}
      </button>
    </div>

    <div
      v-if="loading && !cameraError"
      class="absolute bottom-3 left-3 right-3 z-20 flex flex-col items-center gap-2"
    >
      <span class="px-3 py-1 rounded-full bg-black/75 text-white text-xs font-medium">
        Запуск камеры…
      </span>
      <button
        v-if="showManualStart"
        type="button"
        class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold"
        @click="restartCamera"
      >
        <Camera class="w-4 h-4" />
        Нажмите для запуска камеры
      </button>
    </div>

    <div
      v-else-if="cameraError"
      class="absolute inset-0 z-30 bg-stone-950/95 flex flex-col items-center justify-center p-4 text-center gap-2.5"
    >
      <div class="text-sm font-semibold text-red-400">Не удалось запустить камеру</div>
      <div class="text-xs text-stone-300 max-w-xs">{{ cameraError }}</div>
      <button
        type="button"
        class="mt-1 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold"
        @click="restartCamera"
      >
        <Camera class="w-4 h-4" />
        Повторить
      </button>
    </div>
  </div>
</template>

<style scoped>
.browser-scanner-box {
  height: 260px;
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
</style>
