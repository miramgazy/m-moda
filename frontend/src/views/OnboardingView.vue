<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { CheckCircle2, Loader2, MapPin, ShieldCheck, Truck } from 'lucide-vue-next'

import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'
import { extractApiError } from '@/utils/format'

const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()
const catalogStore = useCatalogStore()

const form = reactive({
  first_name: '',
  last_name: '',
  delivery_type: 'mail',
  delivery_city: '',
  delivery_postal_code: '',
  delivery_address: '',
})

const submitting = ref(false)
const errorMessage = ref('')

onMounted(async () => {
  await catalogStore.fetchDeliverySettings()
  if (authStore.user) {
    form.first_name = authStore.user.first_name || ''
    form.last_name = authStore.user.last_name || ''
    form.delivery_type = authStore.user.delivery_type || 'mail'
    form.delivery_city = authStore.user.delivery_city || ''
    form.delivery_postal_code = authStore.user.delivery_postal_code || ''
    form.delivery_address = authStore.user.delivery_address || ''
  }
})

watch(
  () => form.delivery_type,
  (val) => {
    if (val === 'pickup') {
      form.delivery_city = catalogStore.pickupAddress.city
      form.delivery_postal_code = catalogStore.pickupAddress.postal_code
      form.delivery_address = catalogStore.pickupAddress.address
    } else if (form.delivery_address === catalogStore.pickupAddress.address) {
      form.delivery_city = ''
      form.delivery_postal_code = ''
      form.delivery_address = ''
    }
  },
)

async function handleSubmit() {
  errorMessage.value = ''
  submitting.value = true
  try {
    await authStore.completeOnboarding({
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      delivery_type: form.delivery_type,
      delivery_city: form.delivery_city.trim(),
      delivery_postal_code: form.delivery_postal_code.trim(),
      delivery_address: form.delivery_address.trim(),
    })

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
  } catch (err) {
    errorMessage.value = extractApiError(err, 'Проверьте заполнение всех обязательных полей.')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="max-w-xl mx-auto px-4 py-8 sm:py-12">
    <div
      class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg p-6 sm:p-8 space-y-6"
    >
      <div>
        <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300 text-xs font-medium mb-3">
          <CheckCircle2 class="w-3.5 h-3.5" />
          Телефон подтверждён через Telegram
        </div>
        <h1 class="font-serif text-2xl sm:text-3xl font-semibold">Завершите регистрацию</h1>
        <p class="mt-1 text-sm text-stone-500 dark:text-stone-400">
          Заполните контактные данные и адрес доставки один раз — они будут автоматически подставляться в ваши заказы.
        </p>
      </div>

      <div
        v-if="errorMessage"
        class="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300"
      >
        {{ errorMessage }}
      </div>

      <form class="space-y-5" @submit.prevent="handleSubmit">
        <!-- Locked phone -->
        <div>
          <label class="block text-xs font-medium text-stone-500 dark:text-stone-400 mb-1.5">
            Номер телефона (зафиксирован)
          </label>
          <div
            class="flex items-center justify-between px-4 py-3 rounded-xl bg-stone-100 dark:bg-stone-950 border border-stone-200 dark:border-stone-800"
          >
            <span class="font-semibold text-stone-900 dark:text-stone-100">
              {{ authStore.user?.phone }}
            </span>
            <span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300">
              <ShieldCheck class="w-3.5 h-3.5" />
              Telegram
            </span>
          </div>
        </div>

        <!-- Name fields -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Имя *</label>
            <input
              v-model="form.first_name"
              type="text"
              required
              placeholder="Ваше имя"
              class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Фамилия *</label>
            <input
              v-model="form.last_name"
              type="text"
              required
              placeholder="Ваша фамилия"
              class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            />
          </div>
        </div>

        <!-- Delivery type -->
        <div>
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-2">
            Предпочитаемый способ получения
          </label>
          <div class="grid grid-cols-2 gap-3">
            <button
              type="button"
              class="flex items-center justify-center gap-2 p-3 rounded-xl border text-sm font-medium transition-all"
              :class="
                form.delivery_type === 'mail'
                  ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white'
                  : 'border-stone-200 dark:border-stone-700 hover:border-stone-400'
              "
              @click="form.delivery_type = 'mail'"
            >
              <Truck class="w-4 h-4" />
              Доставка
            </button>
            <button
              type="button"
              class="flex items-center justify-center gap-2 p-3 rounded-xl border text-sm font-medium transition-all"
              :class="
                form.delivery_type === 'pickup'
                  ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white'
                  : 'border-stone-200 dark:border-stone-700 hover:border-stone-400'
              "
              @click="form.delivery_type = 'pickup'"
            >
              <MapPin class="w-4 h-4" />
              Самовывоз
            </button>
          </div>
        </div>

        <div
          v-if="form.delivery_type === 'pickup'"
          class="p-4 rounded-xl bg-brand-50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900/60 text-sm"
        >
          <div class="font-semibold text-stone-900 dark:text-stone-100">Пункт самовывоза</div>
          <div class="mt-1 text-stone-700 dark:text-stone-300">
            г. {{ catalogStore.pickupAddress.city }}, {{ catalogStore.pickupAddress.postal_code }},
            {{ catalogStore.pickupAddress.address }}
          </div>
        </div>

        <div v-else class="space-y-3.5">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div class="sm:col-span-2">
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Город *</label>
              <input
                v-model="form.delivery_city"
                type="text"
                required
                placeholder="Алматы"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Индекс</label>
              <input
                v-model="form.delivery_postal_code"
                type="text"
                placeholder="050000"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Адрес доставки *</label>
            <textarea
              v-model="form.delivery_address"
              rows="2"
              required
              placeholder="Улица, дом, квартира"
              class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            />
          </div>
        </div>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full py-3.5 rounded-2xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
        >
          <Loader2 v-if="submitting" class="w-4 h-4 animate-spin" />
          <span>Сохранить и перейти в каталог</span>
        </button>
      </form>
    </div>
  </div>
</template>
