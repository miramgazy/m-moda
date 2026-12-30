<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  CheckCircle2,
  Loader2,
  LogOut,
  MapPin,
  Package,
  Save,
  ShieldCheck,
  Truck,
  User,
} from 'lucide-vue-next'

import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { extractApiError, formatDateTime, formatPrice } from '@/utils/format'

const router = useRouter()
const authStore = useAuthStore()
const catalogStore = useCatalogStore()

const form = reactive({
  first_name: '',
  last_name: '',
  delivery_type: 'mail',
  delivery_city: '',
  delivery_postal_code: '',
  delivery_address: '',
})

const saving = ref(false)
const saveSuccess = ref(false)
const saveError = ref('')

const orders = ref([])
const ordersLoading = ref(false)

function fillFromUser() {
  if (!authStore.user) return
  form.first_name = authStore.user.first_name || ''
  form.last_name = authStore.user.last_name || ''
  form.delivery_type = authStore.user.delivery_type || 'mail'
  form.delivery_city = authStore.user.delivery_city || ''
  form.delivery_postal_code = authStore.user.delivery_postal_code || ''
  form.delivery_address = authStore.user.delivery_address || ''
}

async function fetchOrders() {
  ordersLoading.value = true
  try {
    orders.value = await api.get('/orders/my/')
  } catch (err) {
    console.error('Failed to load orders:', err)
  } finally {
    ordersLoading.value = false
  }
}

onMounted(async () => {
  await Promise.all([catalogStore.fetchDeliverySettings(), authStore.fetchMe(), fetchOrders()])
  fillFromUser()
})

watch(
  () => form.delivery_type,
  (val) => {
    if (val === 'pickup') {
      form.delivery_city = catalogStore.pickupAddress.city
      form.delivery_postal_code = catalogStore.pickupAddress.postal_code
      form.delivery_address = catalogStore.pickupAddress.address
    }
  },
)

async function saveProfile() {
  saving.value = true
  saveSuccess.value = false
  saveError.value = ''
  try {
    await authStore.updateProfile({
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      delivery_type: form.delivery_type,
      delivery_city: form.delivery_city.trim(),
      delivery_postal_code: form.delivery_postal_code.trim(),
      delivery_address: form.delivery_address.trim(),
    })
    saveSuccess.value = true
    setTimeout(() => {
      saveSuccess.value = false
    }, 3000)
  } catch (err) {
    saveError.value = extractApiError(err, 'Не удалось сохранить изменения.')
  } finally {
    saving.value = false
  }
}

function handleLogout() {
  authStore.logout()
  router.push('/')
}

function statusBadgeClass(status) {
  switch (status) {
    case 'new':
      return 'bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300'
    case 'confirmed':
      return 'bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300'
    case 'shipped':
      return 'bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300'
    case 'delivered':
      return 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300'
    case 'cancelled':
      return 'bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300'
    default:
      return 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300'
  }
}
</script>

<template>
  <div class="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
    <!-- Top bar -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div>
        <h1 class="font-serif text-3xl font-semibold">Личный кабинет</h1>
        <p class="mt-1 text-sm text-stone-500 dark:text-stone-400">
          Управляйте профилем доставки и отслеживайте свои заказы
        </p>
      </div>
      <button
        type="button"
        class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-red-200 dark:border-red-900/70 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40 text-sm font-medium transition-colors self-start sm:self-auto"
        @click="handleLogout"
      >
        <LogOut class="w-4 h-4" />
        Выйти
      </button>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <!-- Profile Form -->
      <section
        class="lg:col-span-5 rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 p-6 shadow-sm space-y-5"
      >
        <div class="flex items-center gap-2.5">
          <User class="w-5 h-5 text-brand-600 dark:text-brand-400" />
          <h2 class="font-serif text-xl font-semibold">Мои данные</h2>
        </div>

        <!-- Verified Telegram info -->
        <div class="p-4 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 space-y-2 text-sm">
          <div class="flex items-center justify-between">
            <span class="text-stone-500">Телефон</span>
            <span class="inline-flex items-center gap-1.5 font-semibold text-stone-900 dark:text-stone-100">
              <ShieldCheck class="w-4 h-4 text-sky-500" />
              {{ authStore.user?.phone }}
            </span>
          </div>
          <div v-if="authStore.user?.telegram_username" class="flex items-center justify-between">
            <span class="text-stone-500">Telegram</span>
            <span class="font-medium text-sky-600 dark:text-sky-400">
              @{{ authStore.user.telegram_username }}
            </span>
          </div>
        </div>

        <div
          v-if="saveError"
          class="p-3 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-xs text-red-700 dark:text-red-300"
        >
          {{ saveError }}
        </div>
        <div
          v-if="saveSuccess"
          class="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2"
        >
          <CheckCircle2 class="w-4 h-4 shrink-0" />
          Профиль успешно обновлён
        </div>

        <form class="space-y-4" @submit.prevent="saveProfile">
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

          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-2">
              Доставка по умолчанию
            </label>
            <div class="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                class="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl border text-xs sm:text-sm font-medium"
                :class="
                  form.delivery_type === 'mail'
                    ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white'
                    : 'border-stone-200 dark:border-stone-700'
                "
                @click="form.delivery_type = 'mail'"
              >
                <Truck class="w-4 h-4" />
                Доставка
              </button>
              <button
                type="button"
                class="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl border text-xs sm:text-sm font-medium"
                :class="
                  form.delivery_type === 'pickup'
                    ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white'
                    : 'border-stone-200 dark:border-stone-700'
                "
                @click="form.delivery_type = 'pickup'"
              >
                <MapPin class="w-4 h-4" />
                Самовывоз
              </button>
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <div class="sm:col-span-2">
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Город</label>
              <input
                v-model="form.delivery_city"
                type="text"
                :readonly="form.delivery_type === 'pickup'"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none read-only:opacity-75"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Индекс</label>
              <input
                v-model="form.delivery_postal_code"
                type="text"
                :readonly="form.delivery_type === 'pickup'"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none read-only:opacity-75"
              />
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Адрес</label>
            <textarea
              v-model="form.delivery_address"
              rows="2"
              :readonly="form.delivery_type === 'pickup'"
              class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none read-only:opacity-75"
            />
          </div>

          <button
            type="submit"
            :disabled="saving"
            class="w-full py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
          >
            <Loader2 v-if="saving" class="w-4 h-4 animate-spin" />
            <Save v-else class="w-4 h-4" />
            <span>Сохранить изменения</span>
          </button>
        </form>
      </section>

      <!-- Orders History -->
      <section
        id="orders"
        class="lg:col-span-7 rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 p-6 shadow-sm space-y-5"
      >
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2.5">
            <Package class="w-5 h-5 text-brand-600 dark:text-brand-400" />
            <h2 class="font-serif text-xl font-semibold">Мои заказы</h2>
          </div>
          <span class="text-xs text-stone-500">{{ orders.length }} шт.</span>
        </div>

        <div v-if="ordersLoading" class="py-12 text-center text-stone-400">
          <Loader2 class="w-6 h-6 animate-spin mx-auto mb-2" />
          <p class="text-sm">Загружаем историю заказов...</p>
        </div>

        <div
          v-else-if="!orders.length"
          class="py-12 text-center rounded-2xl border border-dashed border-stone-200 dark:border-stone-800 space-y-2"
        >
          <Package class="w-8 h-8 mx-auto text-stone-400" />
          <p class="font-medium text-stone-700 dark:text-stone-200">У вас пока нет заказов</p>
          <RouterLink
            to="/catalog"
            class="inline-block mt-2 px-4 py-2 rounded-xl bg-stone-900 dark:bg-brand-600 text-white text-xs font-semibold"
          >
            Перейти в каталог
          </RouterLink>
        </div>

        <div v-else class="space-y-4">
          <article
            v-for="order in orders"
            :key="order.id"
            class="p-4 sm:p-5 rounded-2xl border border-stone-200/80 dark:border-stone-800 bg-stone-50/70 dark:bg-stone-950/60 space-y-3"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div class="font-semibold text-stone-900 dark:text-stone-50">
                  Заказ {{ order.order_number }}
                </div>
                <div class="text-xs text-stone-500">{{ formatDateTime(order.created_at) }}</div>
              </div>
              <span
                class="px-2.5 py-1 rounded-full text-xs font-semibold"
                :class="statusBadgeClass(order.status)"
              >
                {{ order.status_display }}
              </span>
            </div>

            <div class="divide-y divide-stone-200/70 dark:divide-stone-800 text-sm">
              <div
                v-for="item in order.items"
                :key="item.id"
                class="py-2 flex items-start justify-between gap-3"
              >
                <div>
                  <div class="font-medium text-stone-800 dark:text-stone-100">
                    {{ item.product_name }}
                  </div>
                  <div class="text-xs text-stone-500">
                    Арт. {{ item.product_article }}
                    <span v-if="item.selected_color"> • {{ item.selected_color }}</span>
                    <span v-if="item.selected_size"> • Размер {{ item.selected_size }}</span>
                    <span> • {{ item.quantity }} шт.</span>
                  </div>
                </div>
                <div class="font-medium whitespace-nowrap">
                  {{ formatPrice(item.total_price) }}
                </div>
              </div>
            </div>

            <div
              v-if="order.tracking_number"
              class="p-3 rounded-xl bg-sky-50 dark:bg-sky-950/30 border border-sky-200/80 dark:border-sky-900 flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <div>
                <span class="text-stone-600 dark:text-stone-400">Трек-номер:</span>
                <span class="ml-1.5 font-mono font-semibold text-stone-900 dark:text-stone-100">
                  {{ order.tracking_number }}
                </span>
              </div>
              <a
                :href="order.tracking_url"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-700 text-white font-semibold transition-colors"
              >
                Отследить на post.kz →
              </a>
            </div>

            <!-- Leave review CTA or status badge for shipped/delivered orders -->
            <div
              v-if="order.status === 'shipped' || order.status === 'delivered'"
              class="flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <RouterLink
                v-if="!order.has_review"
                :to="`/reviews?order=${order.id}`"
                class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-stone-950 font-semibold transition-colors"
              >
                ⭐ Оставить отзыв о заказе
              </RouterLink>
              <span
                v-else
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900 text-emerald-700 dark:text-emerald-300 font-medium"
              >
                ★ Ваш отзыв ({{ order.review_rating }}/5):
                {{
                  order.review_status === 'approved'
                    ? 'опубликован'
                    : order.review_status === 'rejected'
                      ? 'скрыт модератором'
                      : 'на модерации'
                }}
              </span>
            </div>

            <div class="pt-3 border-t border-stone-200 dark:border-stone-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-stone-500 dark:text-stone-400">
              <div>
                <span class="font-medium text-stone-700 dark:text-stone-300">
                  {{ order.delivery_type === 'pickup' ? 'Самовывоз:' : 'Доставка:' }}
                </span>
                {{ [order.delivery_city, order.delivery_postal_code, order.delivery_address].filter(Boolean).join(', ') }}
              </div>
              <div class="text-right">
                <div v-if="Number(order.delivery_cost) > 0">
                  Доставка: {{ formatPrice(order.delivery_cost) }}
                </div>
                <div class="text-sm font-bold text-stone-900 dark:text-white">
                  Итого: {{ formatPrice(order.total_amount) }}
                </div>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>
