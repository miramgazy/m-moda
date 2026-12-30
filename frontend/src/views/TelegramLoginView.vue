<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { AlertCircle, CheckCircle2, Clock, ExternalLink, Loader2, RefreshCw, Send, Smartphone } from 'lucide-vue-next'

import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { extractApiError } from '@/utils/format'

const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

const state = ref('idle') // idle | waiting | expired | error
const loading = ref(false)
const errorMessage = ref('')
const sessionToken = ref('')
const deepLink = ref('')
const botUsername = ref('')
const expiresAt = ref(null)
const statusLabel = ref('pending')
const secondsLeft = ref(0)

let pollInterval = null
let countdownInterval = null

const formattedTimeLeft = computed(() => {
  const mins = Math.floor(secondsLeft.value / 60)
  const secs = secondsLeft.value % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
})

function stopTimers() {
  if (pollInterval) {
    clearInterval(pollInterval)
    pollInterval = null
  }
  if (countdownInterval) {
    clearInterval(countdownInterval)
    countdownInterval = null
  }
}

onBeforeUnmount(() => {
  stopTimers()
})

function finishAuthenticatedRedirect() {
  stopTimers()
  if (!authStore.isOnboarded) {
    router.replace('/onboarding')
    return
  }

  const pending = authStore.consumePendingCartItem()
  if (pending?.product) {
    cartStore.addItem(pending.product, {
      quantity: pending.quantity,
      selectedColor: pending.selectedColor,
      selectedSize: pending.selectedSize,
    })
  }
  const nextPath = authStore.consumeReturnTo() || '/'
  router.replace(nextPath)
}

function startPolling() {
  stopTimers()

  countdownInterval = setInterval(() => {
    if (!expiresAt.value) return
    const diff = Math.max(0, Math.floor((new Date(expiresAt.value).getTime() - Date.now()) / 1000))
    secondsLeft.value = diff
    if (diff <= 0) {
      stopTimers()
      state.value = 'expired'
    }
  }, 1000)

  pollInterval = setInterval(async () => {
    if (!sessionToken.value) return
    try {
      const res = await authStore.pollStatus(sessionToken.value)
      statusLabel.value = res.status || 'pending'

      if (res.status === 'verified') {
        finishAuthenticatedRedirect()
      } else if (res.status === 'consumed') {
        // Check if another tab already completed login and saved tokens in localStorage
        await authStore.fetchMe()
        if (authStore.isAuthenticated) {
          finishAuthenticatedRedirect()
          return
        }
        stopTimers()
        state.value = 'expired'
      } else if (res.status === 'expired') {
        stopTimers()
        state.value = 'expired'
      }
    } catch {
      // Keep polling on transient network errors
    }
  }, 2000)
}

async function startTelegramLogin() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await authStore.initTelegramAuth()
    sessionToken.value = data.session_token
    deepLink.value = data.deep_link
    botUsername.value = data.bot_username
    expiresAt.value = data.expires_at
    statusLabel.value = 'pending'
    secondsLeft.value = Math.max(
      0,
      Math.floor((new Date(data.expires_at).getTime() - Date.now()) / 1000),
    )
    state.value = 'waiting'
    startPolling()

    // iOS Safari / Android Chrome may block window.open after await; fallback to direct deep-link
    const popup = window.open(data.deep_link, '_blank', 'noopener,noreferrer')
    if (!popup) {
      window.location.href = data.deep_link
    }
  } catch (err) {
    state.value = 'error'
    errorMessage.value = extractApiError(err, 'Не удалось начать вход через Telegram.')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="max-w-lg mx-auto px-4 py-10 sm:py-16">
    <div
      class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg p-6 sm:p-8 space-y-6"
    >
      <!-- Header -->
      <div class="text-center space-y-2">
        <div
          class="w-14 h-14 mx-auto rounded-2xl bg-sky-100 dark:bg-sky-900/40 text-sky-600 dark:text-sky-400 flex items-center justify-center"
        >
          <Send class="w-7 h-7" />
        </div>
        <h1 class="font-serif text-2xl sm:text-3xl font-semibold">Вход через Telegram</h1>
        <p class="text-sm text-stone-500 dark:text-stone-400">
          Быстрая и безопасная авторизация по номеру телефона без паролей и SMS
        </p>
      </div>

      <!-- Pending cart notice -->
      <div
        v-if="authStore.pendingCartItem?.product"
        class="p-3.5 rounded-2xl bg-brand-50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900/60 text-xs sm:text-sm text-stone-700 dark:text-stone-200"
      >
        После входа товар <strong>«{{ authStore.pendingCartItem.product.name }}»</strong> будет автоматически добавлен в корзину.
      </div>

      <!-- Error alert -->
      <div
        v-if="errorMessage"
        class="p-4 rounded-2xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300 flex items-start gap-2.5"
      >
        <AlertCircle class="w-5 h-5 shrink-0 mt-0.5" />
        <span>{{ errorMessage }}</span>
      </div>

      <!-- IDLE / ERROR state -->
      <div v-if="state === 'idle' || state === 'error'" class="space-y-4">
        <button
          type="button"
          :disabled="loading"
          class="w-full py-3.5 px-5 rounded-2xl bg-sky-600 hover:bg-sky-700 text-white font-semibold text-sm sm:text-base flex items-center justify-center gap-2.5 shadow-sm disabled:opacity-60 transition-colors"
          @click="startTelegramLogin"
        >
          <Loader2 v-if="loading" class="w-5 h-5 animate-spin" />
          <Send v-else class="w-5 h-5" />
          <span>Войти через Telegram</span>
        </button>

        <div class="text-xs text-center text-stone-500 dark:text-stone-400">
          Вы будете перенаправлены в официального бота MEDINA MODA для подтверждения номера телефона.
        </div>
      </div>

      <!-- WAITING state -->
      <div v-else-if="state === 'waiting'" class="space-y-5">
        <div class="p-4 rounded-2xl bg-sky-50 dark:bg-sky-950/30 border border-sky-200 dark:border-sky-900 space-y-3">
          <div class="flex items-center justify-between text-sm">
            <span class="inline-flex items-center gap-2 font-semibold text-sky-800 dark:text-sky-300">
              <Loader2 class="w-4 h-4 animate-spin" />
              {{
                statusLabel === 'awaiting_contact'
                  ? 'Ожидаем подтверждение контакта в боте...'
                  : 'Ожидаем запуск бота в Telegram...'
              }}
            </span>
            <span class="inline-flex items-center gap-1 text-xs font-mono text-sky-700 dark:text-sky-400">
              <Clock class="w-3.5 h-3.5" />
              {{ formattedTimeLeft }}
            </span>
          </div>

          <ol class="space-y-2 text-xs sm:text-sm text-stone-700 dark:text-stone-300 list-decimal list-inside">
            <li>Откройте бота <strong>@{{ botUsername }}</strong> и нажмите <strong>«Старт»</strong>.</li>
            <li>
              Нажмите кнопку <strong>«📱 Поделиться контактом»</strong> внизу экрана Telegram.
            </li>
            <li>Вернитесь на эту вкладку — вход выполнится автоматически.</li>
          </ol>
        </div>

        <div class="flex flex-col sm:flex-row gap-2.5">
          <a
            :href="deepLink"
            target="_blank"
            rel="noopener noreferrer"
            class="flex-1 py-3 px-4 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors"
          >
            <ExternalLink class="w-4 h-4" />
            Открыть бота повторно
          </a>
          <button
            type="button"
            class="py-3 px-4 rounded-xl border border-stone-200 dark:border-stone-700 text-sm font-medium text-stone-600 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800 transition-colors"
            @click="startTelegramLogin"
          >
            Новая ссылка
          </button>
        </div>
      </div>

      <!-- EXPIRED state -->
      <div v-else-if="state === 'expired'" class="space-y-4 text-center">
        <div class="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-sm text-amber-800 dark:text-amber-200">
          Время ожидания входа истекло. Нажмите кнопку ниже, чтобы получить новую ссылку.
        </div>
        <button
          type="button"
          class="w-full py-3.5 rounded-2xl bg-sky-600 hover:bg-sky-700 text-white font-semibold text-sm flex items-center justify-center gap-2"
          @click="startTelegramLogin"
        >
          <RefreshCw class="w-4 h-4" />
          Повторить вход через Telegram
        </button>
      </div>

      <!-- Footer steps info -->
      <div class="pt-4 border-t border-stone-100 dark:border-stone-800 grid grid-cols-2 gap-3 text-xs text-stone-500 dark:text-stone-400">
        <div class="flex items-center gap-2">
          <Smartphone class="w-4 h-4 text-brand-500 shrink-0" />
          <span>Номер подтверждается Telegram</span>
        </div>
        <div class="flex items-center gap-2">
          <CheckCircle2 class="w-4 h-4 text-emerald-500 shrink-0" />
          <span>Уведомления о заказах в бот</span>
        </div>
      </div>
    </div>
  </div>
</template>
