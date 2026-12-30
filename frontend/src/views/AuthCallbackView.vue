<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlertCircle, Loader2 } from 'lucide-vue-next'

import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { extractApiError } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

const errorMessage = ref('')

function completeRedirect() {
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

onMounted(async () => {
  const token = String(route.query.token || '').trim()
  if (!token) {
    if (authStore.isAuthenticated) {
      completeRedirect()
      return
    }
    errorMessage.value = 'Отсутствует токен авторизации.'
    return
  }

  try {
    const res = await authStore.exchangeToken(token)
    if (res.status === 'verified') {
      completeRedirect()
      return
    }
    errorMessage.value = res.detail || 'Авторизация ещё не подтверждена. Пожалуйста, поделитесь контактом в боте.'
  } catch (err) {
    // Sync from localStorage in case another tab in the same browser just finished login
    if (!authStore.isAuthenticated) {
      await authStore.fetchMe()
    }
    if (authStore.isAuthenticated) {
      completeRedirect()
      return
    }
    errorMessage.value = extractApiError(err, 'Ссылка для входа недействительна или уже использована.')
  }
})
</script>

<template>
  <div class="max-w-md mx-auto px-4 py-16">
    <div
      class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 p-8 text-center shadow-lg space-y-4"
    >
      <template v-if="!errorMessage">
        <Loader2 class="w-10 h-10 mx-auto animate-spin text-sky-600" />
        <h1 class="font-serif text-xl font-semibold">Завершаем вход...</h1>
        <p class="text-sm text-stone-500 dark:text-stone-400">
          Проверяем подтверждение из Telegram
        </p>
      </template>

      <template v-else>
        <div class="w-12 h-12 mx-auto rounded-full bg-red-100 dark:bg-red-900/40 text-red-600 dark:text-red-400 flex items-center justify-center">
          <AlertCircle class="w-6 h-6" />
        </div>
        <h1 class="font-serif text-xl font-semibold">Не удалось выполнить вход</h1>
        <p class="text-sm text-stone-600 dark:text-stone-300">{{ errorMessage }}</p>
        <RouterLink
          to="/login"
          class="inline-block mt-2 px-5 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-sm font-semibold"
        >
          Попробовать снова
        </RouterLink>
      </template>
    </div>
  </div>
</template>
