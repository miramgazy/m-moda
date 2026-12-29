<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { CheckCircle2, Loader2, MapPin, ShieldCheck, Truck, X } from 'lucide-vue-next'

import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'
import { extractApiError, formatPrice } from '@/utils/format'

const authStore = useAuthStore()
const cartStore = useCartStore()
const catalogStore = useCatalogStore()

const form = reactive({
  first_name: '',
  last_name: '',
  delivery_type: 'mail',
  city: '',
  postal_code: '',
  address: '',
  save_address_to_profile: true,
})

const deliveryCost = ref(0)
const calculatingDelivery = ref(false)
const submitting = ref(false)
const errorMessage = ref('')
const createdOrder = ref(null)

const totalAmount = computed(() => Number(cartStore.subtotal) + Number(deliveryCost.value || 0))

function populateFromProfile() {
  const user = authStore.user
  if (!user) return
  form.first_name = user.first_name || ''
  form.last_name = user.last_name || ''
  form.delivery_type = user.delivery_type || 'mail'
  if (form.delivery_type === 'pickup') {
    form.city = catalogStore.pickupAddress.city
    form.postal_code = catalogStore.pickupAddress.postal_code
    form.address = catalogStore.pickupAddress.address
  } else {
    form.city = user.delivery_city || ''
    form.postal_code = user.delivery_postal_code || ''
    form.address = user.delivery_address || ''
  }
}

async function recalculateDelivery() {
  if (!cartStore.isCheckoutOpen || cartStore.totalCount <= 0) return
  calculatingDelivery.value = true
  try {
    const res = await api.get(
      `/delivery/calculate/?delivery_type=${encodeURIComponent(form.delivery_type)}&quantity=${cartStore.totalCount}`,
    )
    deliveryCost.value = Number(res.cost || 0)
  } catch {
    deliveryCost.value = 0
  } finally {
    calculatingDelivery.value = false
  }
}

watch(
  () => cartStore.isCheckoutOpen,
  (open) => {
    if (open) {
      createdOrder.value = null
      errorMessage.value = ''
      populateFromProfile()
      recalculateDelivery()
    }
  },
)

watch(
  () => form.delivery_type,
  (nextType) => {
    if (nextType === 'pickup') {
      form.city = catalogStore.pickupAddress.city
      form.postal_code = catalogStore.pickupAddress.postal_code
      form.address = catalogStore.pickupAddress.address
    } else if (authStore.user && authStore.user.delivery_type === 'mail') {
      form.city = authStore.user.delivery_city || ''
      form.postal_code = authStore.user.delivery_postal_code || ''
      form.address = authStore.user.delivery_address || ''
    } else {
      form.city = ''
      form.postal_code = ''
      form.address = ''
    }
    recalculateDelivery()
  },
)

async function submitOrder() {
  errorMessage.value = ''
  if (!form.first_name.trim() || !form.last_name.trim()) {
    errorMessage.value = 'Укажите имя и фамилию получателя.'
    return
  }
  if (form.delivery_type === 'mail' && (!form.city.trim() || !form.address.trim())) {
    errorMessage.value = 'Укажите город и адрес доставки.'
    return
  }

  submitting.value = true
  try {
    const payload = {
      items: cartStore.items.map((item) => ({
        product_id: item.product_id,
        quantity: item.quantity,
        selected_color: item.selected_color,
        selected_size: item.selected_size,
      })),
      customer: {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
      },
      delivery: {
        type: form.delivery_type,
        city: form.city.trim(),
        postal_code: form.postal_code.trim(),
        address: form.address.trim(),
      },
      save_address_to_profile: form.save_address_to_profile,
    }

    const order = await api.post('/orders/', payload)
    createdOrder.value = order
    cartStore.clear()
    await Promise.all([catalogStore.fetchProducts(true), authStore.fetchMe()])
  } catch (err) {
    errorMessage.value = extractApiError(err, 'Не удалось оформить заказ. Проверьте данные и остатки.')
    await catalogStore.fetchProducts(true)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="cartStore.isCheckoutOpen"
      class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-sm"
      @click.self="cartStore.closeCheckout()"
    >
      <div
        class="relative w-full max-w-xl max-h-[94dvh] overflow-y-auto rounded-t-3xl sm:rounded-3xl bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 shadow-2xl px-5 pt-6 pb-[calc(1.5rem+env(safe-area-inset-bottom))] sm:p-6"
      >
        <button
          type="button"
          class="absolute top-4 right-4 p-2 rounded-full text-stone-500 hover:bg-stone-100 dark:hover:bg-stone-800"
          @click="cartStore.closeCheckout()"
        >
          <X class="w-5 h-5" />
        </button>

        <!-- Success state -->
        <div v-if="createdOrder" class="py-6 text-center space-y-4">
          <div class="w-16 h-16 mx-auto rounded-full bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
            <CheckCircle2 class="w-9 h-9" />
          </div>
          <div>
            <h2 class="font-serif text-2xl font-semibold">Заказ оформлен!</h2>
            <p class="mt-1 text-sm text-stone-500 dark:text-stone-400">
              Номер заказа:
              <span class="font-semibold text-stone-900 dark:text-white">{{ createdOrder.order_number }}</span>
            </p>
          </div>
          <div class="p-4 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 text-sm space-y-1.5 text-left">
            <div class="flex justify-between">
              <span class="text-stone-500">Товары:</span>
              <span class="font-medium">{{ formatPrice(createdOrder.items_total) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-stone-500">Доставка:</span>
              <span class="font-medium">{{ formatPrice(createdOrder.delivery_cost) }}</span>
            </div>
            <div class="flex justify-between pt-2 border-t border-stone-200 dark:border-stone-800 text-base font-bold">
              <span>Итого:</span>
              <span>{{ formatPrice(createdOrder.total_amount) }}</span>
            </div>
          </div>
          <p class="text-xs text-stone-500 dark:text-stone-400">
            Детали заказа отправлены вам и менеджеру в Telegram.
          </p>
          <button
            type="button"
            class="w-full py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm"
            @click="cartStore.closeCheckout()"
          >
            Вернуться в каталог
          </button>
        </div>

        <!-- Checkout form -->
        <form v-else class="space-y-5" @submit.prevent="submitOrder">
          <div>
            <h2 class="font-serif text-2xl font-semibold">Оформление заказа</h2>
            <p class="mt-1 text-sm text-stone-500 dark:text-stone-400">
              Проверьте данные получателя и способ доставки
            </p>
          </div>

          <div
            v-if="errorMessage"
            class="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300"
          >
            {{ errorMessage }}
          </div>

          <!-- Verified Phone -->
          <div class="p-3.5 rounded-xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 flex items-center justify-between">
            <div>
              <div class="text-xs text-stone-500">Подтверждённый телефон</div>
              <div class="font-semibold text-stone-900 dark:text-stone-100">{{ authStore.user?.phone }}</div>
            </div>
            <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300">
              <ShieldCheck class="w-3.5 h-3.5" />
              Telegram
            </span>
          </div>

          <!-- Customer name -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Имя *</label>
              <input
                v-model="form.first_name"
                type="text"
                required
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Фамилия *</label>
              <input
                v-model="form.last_name"
                type="text"
                required
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>
          </div>

          <!-- Delivery Type -->
          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-2">Способ получения</label>
            <div class="grid grid-cols-2 gap-2.5">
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

          <!-- Pickup info or mail address fields -->
          <div
            v-if="form.delivery_type === 'pickup'"
            class="p-4 rounded-xl bg-brand-50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900/60 text-sm"
          >
            <div class="font-semibold text-stone-900 dark:text-stone-100">Адрес самовывоза</div>
            <div class="mt-1 text-stone-700 dark:text-stone-300">
              г. {{ catalogStore.pickupAddress.city }}, {{ catalogStore.pickupAddress.postal_code }},
              {{ catalogStore.pickupAddress.address }}
            </div>
          </div>

          <div v-else class="space-y-3">
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div class="sm:col-span-2">
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Город *</label>
                <input
                  v-model="form.city"
                  type="text"
                  required
                  placeholder="Например: Алматы"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Индекс</label>
                <input
                  v-model="form.postal_code"
                  type="text"
                  placeholder="050000"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
            </div>
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Адрес доставки *</label>
              <textarea
                v-model="form.address"
                rows="2"
                required
                placeholder="Улица, дом, квартира"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>
          </div>

          <label class="flex items-center gap-2.5 text-sm text-stone-700 dark:text-stone-300 cursor-pointer select-none">
            <input
              v-model="form.save_address_to_profile"
              type="checkbox"
              class="w-4 h-4 rounded border-stone-300 text-brand-600 focus:ring-brand-500"
            />
            <span>Сохранить адрес доставки в профиль</span>
          </label>

          <!-- Summary -->
          <div class="p-4 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 space-y-2 text-sm">
            <div class="flex justify-between">
              <span class="text-stone-500">Товары ({{ cartStore.totalCount }} шт.)</span>
              <span class="font-medium">{{ formatPrice(cartStore.subtotal) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-stone-500">Доставка</span>
              <span v-if="calculatingDelivery" class="text-stone-400">Расчёт...</span>
              <span v-else class="font-medium">{{ formatPrice(deliveryCost) }}</span>
            </div>
            <div class="flex justify-between pt-2 border-t border-stone-200 dark:border-stone-800 text-base font-bold">
              <span>Итого к оплате</span>
              <span>{{ formatPrice(totalAmount) }}</span>
            </div>
          </div>

          <button
            type="submit"
            :disabled="submitting || !cartStore.items.length"
            class="w-full py-3.5 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
          >
            <Loader2 v-if="submitting" class="w-4 h-4 animate-spin" />
            <span>{{ submitting ? 'Оформляем заказ...' : 'Подтвердить заказ' }}</span>
          </button>
        </form>
      </div>
    </div>
  </Teleport>
</template>
