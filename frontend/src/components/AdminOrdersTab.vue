<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  AlertCircle,
  Barcode,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  Package,
  RefreshCw,
  Search,
  Send,
  X,
} from 'lucide-vue-next'

import { adminApi } from '@/api/client'
import BrowserBarcodeScanner from '@/components/BrowserBarcodeScanner.vue'
import { extractApiError, formatDateTime, formatPrice } from '@/utils/format'

const emit = defineEmits(['unauthorized'])

const STATUS_OPTIONS = [
  { value: 'new', label: 'Новый' },
  { value: 'confirmed', label: 'Подтверждён' },
  { value: 'shipped', label: 'Отправлен' },
  { value: 'delivered', label: 'Доставлен' },
  { value: 'cancelled', label: 'Отменён' },
]

const FILTER_TABS = [
  { value: '', label: 'Все' },
  { value: 'new', label: 'Новые' },
  { value: 'confirmed', label: 'Подтверждённые' },
  { value: 'shipped', label: 'Отправленные' },
  { value: 'delivered', label: 'Доставленные' },
  { value: 'cancelled', label: 'Отменённые' },
]

const DAY_OPTIONS = [
  { value: '7', label: '7 дней' },
  { value: '30', label: '30 дней' },
  { value: '90', label: '90 дней' },
  { value: 'all', label: 'За всё время' },
]

const orders = ref([])
const counts = ref({
  all: 0,
  new: 0,
  confirmed: 0,
  shipped: 0,
  delivered: 0,
  cancelled: 0,
})
const totalMatched = ref(0)
const loading = ref(false)
const feedback = ref({ type: '', message: '' })

const searchQuery = ref('')
const statusFilter = ref('')
const daysFilter = ref('30')
const showSearchCamera = ref(false)
const expandedOrderIds = ref(new Set())
const updatingStatusIds = ref(new Set())

// Tracking modal state
const trackingModalOrder = ref(null)
const trackingInput = ref('')
const trackingInputRef = ref(null)
const showTrackingCamera = ref(false)
const trackingSaving = ref(false)
const trackingError = ref('')

let searchDebounceTimer = null

const cleanedTracking = computed(() => trackingInput.value.replace(/\s+/g, '').toUpperCase())

function canFillTracking(order) {
  return !['shipped', 'delivered', 'cancelled'].includes(order.status)
}

function statusBadgeClass(st) {
  switch (st) {
    case 'new':
      return 'bg-blue-50 dark:bg-blue-950/50 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800'
    case 'confirmed':
      return 'bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border-violet-200 dark:border-violet-800'
    case 'shipped':
      return 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800'
    case 'delivered':
      return 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800'
    case 'cancelled':
      return 'bg-red-50 dark:bg-red-950/50 text-red-700 dark:text-red-300 border-red-200 dark:border-red-800'
    default:
      return 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 border-stone-200 dark:border-stone-700'
  }
}

function formatAddress(order) {
  const parts = [order.delivery_city, order.delivery_postal_code, order.delivery_address].filter(Boolean)
  if (!parts.length) return order.delivery_type === 'pickup' ? 'Самовывоз' : 'Не указан'
  return parts.join(', ')
}

function toggleExpand(orderId) {
  const next = new Set(expandedOrderIds.value)
  if (next.has(orderId)) {
    next.delete(orderId)
  } else {
    next.add(orderId)
  }
  expandedOrderIds.value = next
}

async function fetchOrders() {
  loading.value = true
  try {
    const params = new URLSearchParams()
    params.set('days', daysFilter.value)
    if (statusFilter.value) params.set('status', statusFilter.value)
    if (searchQuery.value.trim()) params.set('search', searchQuery.value.trim())

    const data = await adminApi.get(`/admin/orders/?${params.toString()}`)
    orders.value = Array.isArray(data.results) ? data.results : []
    totalMatched.value = Number(data.total || orders.value.length)
    if (data.counts) {
      counts.value = { ...counts.value, ...data.counts }
    }
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      emit('unauthorized')
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось загрузить список заказов.'),
    }
  } finally {
    loading.value = false
  }
}

function handleSearchEnter() {
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
    searchDebounceTimer = null
  }
  fetchOrders().then(() => {
    // Convenient USB-scanner flow: if scanning an order QR matched 1 eligible order, open tracking modal directly
    if (searchQuery.value.trim() && orders.value.length === 1 && canFillTracking(orders.value[0])) {
      const only = orders.value[0]
      if (only.order_number.toLowerCase() === searchQuery.value.trim().toLowerCase()) {
        openTrackingModal(only)
      }
    }
  })
}

function onSearchQrDetected(rawValue) {
  showSearchCamera.value = false
  const cleaned = String(rawValue || '').trim()
  const match = cleaned.match(/MM-\d{8}-[A-Z0-9]+/i)
  searchQuery.value = match ? match[0].toUpperCase() : cleaned
  handleSearchEnter()
}

async function updateOrderStatus(order, newStatus) {
  if (!newStatus || newStatus === order.status) return
  feedback.value = { type: '', message: '' }

  const busy = new Set(updatingStatusIds.value)
  busy.add(order.id)
  updatingStatusIds.value = busy

  try {
    const updated = await adminApi.patch(`/admin/orders/${order.id}/status/`, {
      status: newStatus,
    })
    const idx = orders.value.findIndex((o) => o.id === order.id)
    if (idx >= 0) {
      orders.value[idx] = updated
    }
    feedback.value = {
      type: 'success',
      message: `Статус заказа ${updated.order_number} изменён на «${updated.status_display}».`,
    }
    // Refresh counts & filtered list
    await fetchOrders()
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      emit('unauthorized')
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось обновить статус заказа.'),
    }
  } finally {
    const next = new Set(updatingStatusIds.value)
    next.delete(order.id)
    updatingStatusIds.value = next
  }
}

async function openTrackingModal(order) {
  trackingModalOrder.value = order
  trackingInput.value = order.tracking_number || ''
  trackingError.value = ''
  showTrackingCamera.value = false
  await nextTick()
  trackingInputRef.value?.focus()
}

function closeTrackingModal() {
  if (trackingSaving.value) return
  trackingModalOrder.value = null
  trackingInput.value = ''
  trackingError.value = ''
  showTrackingCamera.value = false
}

function onTrackingBarcodeDetected(rawValue) {
  const cleaned = String(rawValue || '').replace(/\s+/g, '').toUpperCase()
  if (!cleaned) return
  if (
    trackingModalOrder.value &&
    (cleaned === trackingModalOrder.value.order_number.toUpperCase() || cleaned.startsWith('MM-'))
  ) {
    trackingError.value = 'Отсканирован QR самого заказа. Наведите камеру на штрихкод трек-номера посылки.'
    return
  }
  trackingError.value = ''
  trackingInput.value = cleaned
  showTrackingCamera.value = false
  nextTick(() => trackingInputRef.value?.focus())
}

async function submitTracking() {
  if (!trackingModalOrder.value || trackingSaving.value) return
  const code = cleanedTracking.value
  if (code.length < 5) {
    trackingError.value = 'Введите корректный трек-номер (минимум 5 символов).'
    return
  }

  trackingSaving.value = true
  trackingError.value = ''
  feedback.value = { type: '', message: '' }
  try {
    const updated = await adminApi.post('/scanner/order/tracking/', {
      order_number: trackingModalOrder.value.order_number,
      tracking_number: code,
    })
    const notifyNote = updated.telegram_notified
      ? 'Уведомление со ссылкой post.kz отправлено клиенту в Telegram.'
      : `Трек сохранён (${updated.telegram_message || 'Telegram не отправлен'}).`

    feedback.value = {
      type: 'success',
      message: `Заказу ${updated.order_number} присвоен трек ${updated.tracking_number}, статус: «${updated.status_display}». ${notifyNote}`,
    }

    trackingModalOrder.value = null
    trackingInput.value = ''
    showTrackingCamera.value = false
    await fetchOrders()
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      emit('unauthorized')
      return
    }
    trackingError.value = extractApiError(err, 'Не удалось сохранить трек-номер.')
  } finally {
    trackingSaving.value = false
  }
}

function onKeydown(e) {
  if (e.key === 'Escape' && trackingModalOrder.value) {
    closeTrackingModal()
  }
}

watch([statusFilter, daysFilter], () => {
  fetchOrders()
})

watch(searchQuery, () => {
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(() => {
    fetchOrders()
  }, 320)
})

onMounted(() => {
  fetchOrders()
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <section class="space-y-4">
    <!-- Header + Controls -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div>
        <h2 class="font-serif text-lg font-semibold flex items-center gap-2">
          <Package class="w-5 h-5 text-brand-600 dark:text-brand-400" />
          Заказы магазина
        </h2>
        <p class="text-xs text-stone-500 dark:text-stone-400">
          Поиск по номеру заказа (поддерживается USB-сканер и камера), телефону или имени клиента
        </p>
      </div>

      <div class="flex items-center gap-2">
        <select
          v-model="daysFilter"
          class="px-3 py-2 rounded-xl border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-950 text-xs font-medium focus:ring-2 focus:ring-brand-500 focus:outline-none"
        >
          <option v-for="d in DAY_OPTIONS" :key="d.value" :value="d.value">
            {{ d.label }}
          </option>
        </select>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-stone-200 dark:border-stone-700 text-xs font-medium hover:bg-stone-100 dark:hover:bg-stone-800"
          @click="fetchOrders"
        >
          <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />
          Обновить
        </button>
      </div>
    </div>

    <!-- Feedback banner -->
    <div
      v-if="feedback.message"
      class="p-3.5 rounded-2xl text-sm flex items-start justify-between gap-2.5 border"
      :class="
        feedback.type === 'success'
          ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-900 text-emerald-800 dark:text-emerald-200'
          : 'bg-red-50 dark:bg-red-950/50 border-red-200 dark:border-red-900 text-red-700 dark:text-red-300'
      "
    >
      <div class="flex items-start gap-2">
        <CheckCircle2 v-if="feedback.type === 'success'" class="w-4 h-4 shrink-0 mt-0.5" />
        <AlertCircle v-else class="w-4 h-4 shrink-0 mt-0.5" />
        <span>{{ feedback.message }}</span>
      </div>
      <button type="button" class="text-current opacity-70 hover:opacity-100" @click="feedback.message = ''">
        <X class="w-4 h-4" />
      </button>
    </div>

    <!-- Search Bar + Camera Scan button -->
    <div class="flex items-center gap-2">
      <div class="relative flex-1">
        <Search class="w-4 h-4 text-stone-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Номер заказа (MM-...), телефон или имя клиента — можно сканировать"
          class="w-full pl-10 pr-9 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
          @keydown.enter.prevent="handleSearchEnter"
        />
        <button
          v-if="searchQuery"
          type="button"
          class="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-stone-400 hover:text-stone-700 dark:hover:text-stone-200"
          title="Очистить поиск"
          @click="searchQuery = ''"
        >
          <X class="w-4 h-4" />
        </button>
      </div>

      <button
        type="button"
        class="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-colors border"
        :class="
          showSearchCamera
            ? 'bg-sky-600 text-white border-sky-600'
            : 'bg-sky-50 dark:bg-sky-950/30 text-sky-700 dark:text-sky-300 border-sky-200 dark:border-sky-800 hover:bg-sky-100 dark:hover:bg-sky-900/50'
        "
        title="Сканировать QR заказа камерой"
        @click="showSearchCamera = !showSearchCamera"
      >
        <Camera class="w-4 h-4" />
        <span class="hidden sm:inline">{{ showSearchCamera ? 'Скрыть камеру' : 'Сканировать QR' }}</span>
      </button>
    </div>

    <!-- Inline camera for searching order by QR -->
    <div v-if="showSearchCamera" class="space-y-2">
      <BrowserBarcodeScanner
        hint="Наведите камеру на QR-код заказа на чеке"
        @detect="onSearchQrDetected"
      />
    </div>

    <!-- Status filter pills -->
    <div class="flex flex-nowrap overflow-x-auto no-scrollbar gap-1.5 pb-1 -mx-1 px-1">
      <button
        v-for="tab in FILTER_TABS"
        :key="tab.value || 'all'"
        type="button"
        class="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-colors border"
        :class="
          statusFilter === tab.value
            ? 'bg-stone-900 dark:bg-brand-600 text-white border-stone-900 dark:border-brand-600'
            : 'bg-stone-50 dark:bg-stone-950 text-stone-700 dark:text-stone-300 border-stone-200 dark:border-stone-800 hover:bg-stone-100 dark:hover:bg-stone-800'
        "
        @click="statusFilter = tab.value"
      >
        <span>{{ tab.label }}</span>
        <span
          class="px-1.5 py-0.2 rounded-full text-[11px]"
          :class="statusFilter === tab.value ? 'bg-white/20' : 'bg-stone-200/80 dark:bg-stone-800'"
        >
          {{ counts[tab.value || 'all'] ?? 0 }}
        </span>
      </button>
    </div>

    <!-- Loading / Empty -->
    <div v-if="loading && !orders.length" class="py-12 text-center text-stone-400">
      <Loader2 class="w-6 h-6 animate-spin mx-auto mb-2" />
      <p class="text-sm">Загружаем заказы…</p>
    </div>

    <div
      v-else-if="!orders.length"
      class="p-8 rounded-2xl border border-dashed border-stone-300 dark:border-stone-700 text-center space-y-1 text-sm text-stone-500"
    >
      <p class="font-medium text-stone-700 dark:text-stone-300">Заказов не найдено</p>
      <p class="text-xs">Попробуйте изменить статус, период или поисковый запрос.</p>
    </div>

    <!-- Orders Table (Desktop) & Cards (Mobile) -->
    <template v-else>
      <div class="text-xs text-stone-500 dark:text-stone-400">
        Показано: <strong>{{ orders.length }}</strong> из {{ totalMatched }}
      </div>

      <!-- Desktop Table -->
      <div class="hidden md:block overflow-x-auto rounded-2xl border border-stone-200 dark:border-stone-800">
        <table class="w-full text-left text-xs border-collapse">
          <thead class="bg-stone-50 dark:bg-stone-950 text-stone-500 dark:text-stone-400 border-b border-stone-200 dark:border-stone-800">
            <tr>
              <th class="py-3 px-3.5 font-semibold">Заказ</th>
              <th class="py-3 px-3.5 font-semibold">Клиент</th>
              <th class="py-3 px-3.5 font-semibold">Доставка и сумма</th>
              <th class="py-3 px-3.5 font-semibold">Состояние</th>
              <th class="py-3 px-3.5 font-semibold text-right">Действие / Трек-код</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-stone-200/80 dark:divide-stone-800 bg-white dark:bg-stone-900">
            <template v-for="order in orders" :key="order.id">
              <tr class="hover:bg-stone-50/70 dark:hover:bg-stone-800/40 transition-colors">
                <td class="py-3 px-3.5 align-top">
                  <div class="font-mono font-bold text-stone-900 dark:text-stone-100">
                    {{ order.order_number }}
                  </div>
                  <div class="text-[11px] text-stone-500 mt-0.5">
                    {{ formatDateTime(order.created_at) }}
                  </div>
                  <button
                    type="button"
                    class="mt-1 inline-flex items-center gap-0.5 text-[11px] text-brand-600 dark:text-brand-400 hover:underline"
                    @click="toggleExpand(order.id)"
                  >
                    <span>Товары ({{ order.items?.length || 0 }})</span>
                    <ChevronUp v-if="expandedOrderIds.has(order.id)" class="w-3 h-3" />
                    <ChevronDown v-else class="w-3 h-3" />
                  </button>
                </td>

                <td class="py-3 px-3.5 align-top">
                  <div class="font-semibold text-stone-900 dark:text-stone-100">
                    {{ order.customer_name }}
                  </div>
                  <div class="font-mono text-[11px] text-stone-500 mt-0.5">
                    {{ order.customer_phone }}
                  </div>
                </td>

                <td class="py-3 px-3.5 align-top max-w-[230px]">
                  <div class="font-bold text-stone-900 dark:text-stone-100">
                    {{ formatPrice(order.total_amount) }}
                  </div>
                  <div class="text-[11px] text-stone-500 mt-0.5 truncate" :title="formatAddress(order)">
                    {{ order.delivery_type === 'pickup' ? 'Самовывоз' : 'Доставка' }} • {{ formatAddress(order) }}
                  </div>
                </td>

                <td class="py-3 px-3.5 align-top">
                  <select
                    :value="order.status"
                    :disabled="updatingStatusIds.has(order.id)"
                    class="px-2.5 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer focus:outline-none focus:ring-2 focus:ring-brand-500 disabled:opacity-50"
                    :class="statusBadgeClass(order.status)"
                    @change="updateOrderStatus(order, $event.target.value)"
                  >
                    <option
                      v-for="opt in STATUS_OPTIONS"
                      :key="opt.value"
                      :value="opt.value"
                      class="bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100"
                    >
                      {{ opt.label }}
                    </option>
                  </select>
                </td>

                <td class="py-3 px-3.5 align-top text-right">
                  <div class="flex flex-col items-end gap-1.5">
                    <button
                      v-if="canFillTracking(order)"
                      type="button"
                      class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white text-xs font-semibold transition-colors whitespace-nowrap"
                      @click="openTrackingModal(order)"
                    >
                      <Barcode class="w-3.5 h-3.5" />
                      Заполнить трек-код
                    </button>

                    <a
                      v-if="order.tracking_number"
                      :href="order.tracking_url"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 text-sky-700 dark:text-sky-300 font-mono text-[11px] font-semibold hover:bg-sky-100 dark:hover:bg-sky-900/50"
                    >
                      {{ order.tracking_number }}
                      <ExternalLink class="w-3 h-3" />
                    </a>

                    <span
                      v-if="!canFillTracking(order) && !order.tracking_number"
                      class="text-stone-400"
                    >
                      —
                    </span>
                  </div>
                </td>
              </tr>

              <!-- Expandable order items row -->
              <tr v-if="expandedOrderIds.has(order.id)" class="bg-stone-50/90 dark:bg-stone-950/70">
                <td colspan="5" class="px-4 py-3">
                  <div class="text-[11px] space-y-1.5">
                    <div class="text-stone-500 dark:text-stone-400">
                      <strong>Адрес:</strong> {{ formatAddress(order) }}
                    </div>
                    <div class="divide-y divide-stone-200/70 dark:divide-stone-800">
                      <div
                        v-for="item in order.items"
                        :key="item.id"
                        class="py-1 flex items-center justify-between gap-3"
                      >
                        <span>
                          <strong>{{ item.product_name }}</strong>
                          <span class="text-stone-500"> [{{ item.product_article }}]</span>
                          <span v-if="item.selected_color || item.selected_size" class="text-stone-500">
                            ({{ [item.selected_color, item.selected_size].filter(Boolean).join(', ') }})
                          </span>
                          × {{ item.quantity }} шт.
                        </span>
                        <span class="font-semibold whitespace-nowrap">{{ formatPrice(item.total_price) }}</span>
                      </div>
                    </div>
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>

      <!-- Mobile Cards -->
      <div class="md:hidden space-y-3">
        <article
          v-for="order in orders"
          :key="order.id"
          class="p-4 rounded-2xl border border-stone-200 dark:border-stone-800 bg-stone-50/70 dark:bg-stone-950/60 space-y-3 text-xs"
        >
          <div class="flex items-start justify-between gap-2">
            <div>
              <div class="font-mono font-bold text-sm text-stone-900 dark:text-stone-100">
                {{ order.order_number }}
              </div>
              <div class="text-[11px] text-stone-500">{{ formatDateTime(order.created_at) }}</div>
            </div>

            <select
              :value="order.status"
              :disabled="updatingStatusIds.has(order.id)"
              class="px-2.5 py-1.5 rounded-lg border text-xs font-semibold focus:outline-none disabled:opacity-50"
              :class="statusBadgeClass(order.status)"
              @change="updateOrderStatus(order, $event.target.value)"
            >
              <option
                v-for="opt in STATUS_OPTIONS"
                :key="opt.value"
                :value="opt.value"
                class="bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100"
              >
                {{ opt.label }}
              </option>
            </select>
          </div>

          <div class="space-y-0.5">
            <div class="font-semibold text-stone-800 dark:text-stone-200">
              {{ order.customer_name }} • <span class="font-mono">{{ order.customer_phone }}</span>
            </div>
            <div class="text-stone-500 dark:text-stone-400">
              {{ order.delivery_type === 'pickup' ? 'Самовывоз' : 'Доставка' }}: {{ formatAddress(order) }}
            </div>
            <div class="font-bold text-sm text-stone-900 dark:text-white pt-0.5">
              {{ formatPrice(order.total_amount) }}
            </div>
          </div>

          <!-- Items toggle -->
          <div>
            <button
              type="button"
              class="inline-flex items-center gap-1 text-brand-600 dark:text-brand-400 font-medium"
              @click="toggleExpand(order.id)"
            >
              <span>Состав заказа ({{ order.items?.length || 0 }})</span>
              <ChevronUp v-if="expandedOrderIds.has(order.id)" class="w-3.5 h-3.5" />
              <ChevronDown v-else class="w-3.5 h-3.5" />
            </button>
            <div
              v-if="expandedOrderIds.has(order.id)"
              class="mt-2 pt-2 border-t border-stone-200 dark:border-stone-800 space-y-1 text-[11px]"
            >
              <div v-for="item in order.items" :key="item.id" class="flex justify-between gap-2">
                <span>{{ item.product_name }} × {{ item.quantity }}</span>
                <span class="font-semibold whitespace-nowrap">{{ formatPrice(item.total_price) }}</span>
              </div>
            </div>
          </div>

          <!-- Tracking link or Fill Tracking CTA -->
          <div class="pt-2 border-t border-stone-200 dark:border-stone-800 flex flex-col gap-2">
            <a
              v-if="order.tracking_number"
              :href="order.tracking_url"
              target="_blank"
              rel="noopener noreferrer"
              class="w-full py-2 px-3 rounded-xl bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 text-sky-700 dark:text-sky-300 font-mono font-semibold text-center inline-flex items-center justify-center gap-1.5"
            >
              Трек: {{ order.tracking_number }}
              <ExternalLink class="w-3.5 h-3.5" />
            </a>

            <button
              v-if="canFillTracking(order)"
              type="button"
              class="w-full py-2.5 px-4 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
              @click="openTrackingModal(order)"
            >
              <Barcode class="w-4 h-4" />
              Заполнить трек-код
            </button>
          </div>
        </article>
      </div>
    </template>

    <!-- Tracking Input & Camera Modal -->
    <Teleport to="body">
      <div
        v-if="trackingModalOrder"
        class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/60 backdrop-blur-sm p-0 sm:p-4"
        @click.self="closeTrackingModal"
      >
        <div
          class="w-full sm:max-w-lg max-h-[92dvh] overflow-y-auto rounded-t-3xl sm:rounded-3xl bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 shadow-2xl p-5 sm:p-6 pb-[calc(1.25rem+env(safe-area-inset-bottom))] space-y-4"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <div class="text-xs text-stone-500 dark:text-stone-400">Присвоение трек-номера</div>
              <h3 class="font-mono text-lg font-bold text-stone-900 dark:text-stone-50">
                {{ trackingModalOrder.order_number }}
              </h3>
            </div>
            <button
              type="button"
              class="p-2 rounded-xl text-stone-400 hover:text-stone-700 dark:hover:text-stone-200 hover:bg-stone-100 dark:hover:bg-stone-800"
              @click="closeTrackingModal"
            >
              <X class="w-5 h-5" />
            </button>
          </div>

          <!-- Compact order info -->
          <div class="p-3.5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200/80 dark:border-stone-800 text-xs space-y-1">
            <div class="font-semibold text-stone-900 dark:text-stone-100">
              {{ trackingModalOrder.customer_name }} • <span class="font-mono">{{ trackingModalOrder.customer_phone }}</span>
            </div>
            <div class="text-stone-500 dark:text-stone-400">
              {{ formatAddress(trackingModalOrder) }}
            </div>
            <div v-if="trackingModalOrder.items?.length" class="pt-1.5 mt-1.5 border-t border-stone-200 dark:border-stone-800 space-y-0.5">
              <div v-for="item in trackingModalOrder.items" :key="item.id" class="flex justify-between gap-2">
                <span>{{ item.product_name }} × {{ item.quantity }}</span>
                <span class="font-semibold whitespace-nowrap">{{ formatPrice(item.total_price) }}</span>
              </div>
            </div>
          </div>

          <!-- Error in modal -->
          <div
            v-if="trackingError"
            class="p-3 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-xs text-red-700 dark:text-red-300 flex items-start gap-2"
          >
            <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" />
            <span>{{ trackingError }}</span>
          </div>

          <!-- Camera scanner inside modal -->
          <div v-if="showTrackingCamera" class="space-y-2">
            <BrowserBarcodeScanner
              hint="Наведите камеру на штрихкод трек-номера (например AP083440484KZ)"
              :wide-frame="true"
              @detect="onTrackingBarcodeDetected"
            />
          </div>

          <form class="space-y-4" @submit.prevent="submitTracking">
            <div>
              <div class="flex items-center justify-between gap-2 mb-1.5">
                <label class="text-xs font-medium text-stone-600 dark:text-stone-300">
                  Трек-номер посылки (USB-сканер, клавиатура или камера)
                </label>
                <button
                  type="button"
                  class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors"
                  :class="
                    showTrackingCamera
                      ? 'bg-sky-600 text-white'
                      : 'bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-300 border border-sky-200 dark:border-sky-800'
                  "
                  @click="showTrackingCamera = !showTrackingCamera"
                >
                  <Camera class="w-3.5 h-3.5" />
                  {{ showTrackingCamera ? 'Скрыть камеру' : 'Камера' }}
                </button>
              </div>

              <input
                ref="trackingInputRef"
                v-model="trackingInput"
                type="text"
                required
                autocomplete="off"
                autocapitalize="characters"
                placeholder="AP083440484KZ"
                class="w-full px-4 py-3 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 font-mono text-base font-bold tracking-wider text-center uppercase focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />

              <div
                v-if="cleanedTracking"
                class="mt-2 p-2.5 rounded-xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 text-[11px] text-stone-500 dark:text-stone-400 break-all"
              >
                Ссылка клиенту:
                <code class="text-sky-600 dark:text-sky-400 font-mono">
                  https://post.kz/services/postal/{{ cleanedTracking }}
                </code>
              </div>

              <p class="mt-1.5 text-[11px] text-stone-500 dark:text-stone-400">
                После сохранения статус заказа автоматически сменится на <strong>«Отправлен»</strong>, а клиенту придёт уведомление в Telegram.
              </p>
            </div>

            <div class="flex flex-col-reverse sm:flex-row gap-2.5">
              <button
                type="button"
                :disabled="trackingSaving"
                class="sm:w-auto px-4 py-3 rounded-xl border border-stone-200 dark:border-stone-700 text-sm font-medium text-stone-700 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800"
                @click="closeTrackingModal"
              >
                Отмена
              </button>

              <button
                type="submit"
                :disabled="trackingSaving || cleanedTracking.length < 5"
                class="flex-1 py-3 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
              >
                <Loader2 v-if="trackingSaving" class="w-4 h-4 animate-spin" />
                <Send v-else class="w-4 h-4" />
                <span>{{ trackingSaving ? 'Сохраняем и отправляем…' : 'Подтвердить и отправить клиенту' }}</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </Teleport>
  </section>
</template>
