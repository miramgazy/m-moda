<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  MapPin,
  MessageSquareHeart,
  Package,
  Send,
  ShieldCheck,
  Sparkles,
  Star,
  X,
} from 'lucide-vue-next'

import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { extractApiError, formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const RATING_LABELS = {
  1: 'Очень плохо',
  2: 'Плохо',
  3: 'Нормально',
  4: 'Хорошо',
  5: 'Отлично!',
}

const loading = ref(true)
const summary = ref({
  average_rating: 0,
  total_count: 0,
  distribution: { 5: 0, 4: 0, 3: 0, 2: 0, 1: 0 },
})
const reviews = ref([])

const ratingFilter = ref('') // '' | '5' | '4' | '3' | '1,2'
const sortOrder = ref('newest') // newest | highest | lowest

// Review submission state
const inviteToken = ref('')
const inviteOrder = ref(null)
const inviteError = ref('')
const inviteLoading = ref(false)

const eligibleOrders = ref([])
const eligibleLoading = ref(false)
const showForm = ref(false)
const selectedOrderId = ref('')
const hoverRating = ref(0)
const submitting = ref(false)
const submitError = ref('')
const submitSuccess = ref('')

const form = reactive({
  rating: 5,
  author_name: '',
  product_id: '',
  comment: '',
})

const activeOrderForForm = computed(() => {
  if (inviteOrder.value) return inviteOrder.value
  return eligibleOrders.value.find((o) => o.order_id === selectedOrderId.value) || null
})

const activeRatingLabel = computed(() => {
  const r = hoverRating.value || form.rating
  return RATING_LABELS[r] || ''
})

function starPercent(star) {
  const total = summary.value.total_count || 0
  if (!total) return 0
  const cnt = Number(summary.value.distribution?.[String(star)] || 0)
  return Math.round((cnt / total) * 100)
}

function getInitials(name) {
  const parts = String(name || 'К').trim().split(/\s+/)
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase()
  }
  return (parts[0]?.[0] || 'К').toUpperCase()
}

function prefillFromOrder(order) {
  if (!order) return
  if (!form.author_name.trim()) {
    form.author_name = order.suggested_author_name || ''
  }
  if (order.items?.length && order.items[0].product_id) {
    form.product_id = order.items[0].product_id
  } else {
    form.product_id = ''
  }
}

async function fetchReviews() {
  loading.value = true
  try {
    const params = new URLSearchParams()
    if (ratingFilter.value) params.set('rating', ratingFilter.value)
    if (sortOrder.value) params.set('sort', sortOrder.value)
    const qs = params.toString()
    const data = await api.get(`/reviews/${qs ? `?${qs}` : ''}`)
    if (data?.summary) {
      summary.value = data.summary
    }
    reviews.value = Array.isArray(data?.results) ? data.results : []
  } catch (err) {
    console.error('Failed to load reviews:', err)
  } finally {
    loading.value = false
  }
}

async function loadInviteIfPresent() {
  const token = String(route.query.token || '').trim()
  if (!token) return
  inviteToken.value = token
  inviteLoading.value = true
  inviteError.value = ''
  try {
    const data = await api.get(`/reviews/invite/?token=${encodeURIComponent(token)}`)
    inviteOrder.value = data
    if (!data.already_reviewed) {
      showForm.value = true
      prefillFromOrder(data)
    }
  } catch (err) {
    inviteError.value = extractApiError(err, 'Ссылка для отзыва не найдена или недействительна.')
  } finally {
    inviteLoading.value = false
  }
}

async function loadEligibleOrders() {
  if (!authStore.isAuthenticated) {
    eligibleOrders.value = []
    return
  }
  eligibleLoading.value = true
  try {
    const data = await api.get('/reviews/eligible-orders/')
    eligibleOrders.value = Array.isArray(data) ? data : []

    const queryOrderId = String(route.query.order || '').trim()
    if (queryOrderId) {
      const matched = eligibleOrders.value.find((o) => o.order_id === queryOrderId)
      if (matched) {
        selectedOrderId.value = matched.order_id
        prefillFromOrder(matched)
        showForm.value = true
      }
    } else if (eligibleOrders.value.length && !selectedOrderId.value) {
      selectedOrderId.value = eligibleOrders.value[0].order_id
      prefillFromOrder(eligibleOrders.value[0])
    }
  } catch {
    eligibleOrders.value = []
  } finally {
    eligibleLoading.value = false
  }
}

function handleOpenFormClick() {
  submitError.value = ''
  submitSuccess.value = ''
  if (inviteOrder.value && !inviteOrder.value.already_reviewed) {
    showForm.value = true
    return
  }
  if (!authStore.isAuthenticated) {
    authStore.setReturnTo('/reviews')
    router.push('/login')
    return
  }
  if (eligibleOrders.value.length > 0) {
    if (!selectedOrderId.value) {
      selectedOrderId.value = eligibleOrders.value[0].order_id
    }
    prefillFromOrder(activeOrderForForm.value)
    showForm.value = true
  } else {
    showForm.value = true
  }
}

async function submitReview() {
  if (submitting.value) return
  submitError.value = ''
  submitSuccess.value = ''

  if (!form.rating || form.rating < 1 || form.rating > 5) {
    submitError.value = 'Пожалуйста, выберите оценку от 1 до 5 звёзд.'
    return
  }
  if (form.comment.trim().length < 5) {
    submitError.value = 'Напишите хотя бы несколько слов в отзыве.'
    return
  }

  submitting.value = true
  try {
    const payload = {
      rating: form.rating,
      author_name: form.author_name.trim(),
      comment: form.comment.trim(),
    }
    if (form.product_id) {
      payload.product_id = form.product_id
    }
    if (inviteToken.value && inviteOrder.value) {
      payload.review_token = inviteToken.value
    } else if (selectedOrderId.value) {
      payload.order_id = selectedOrderId.value
    }

    const res = await api.post('/reviews/', payload)
    submitSuccess.value =
      res?.detail ||
      'Спасибо за ваш отзыв! Он отправлен на модерацию и появится на сайте после проверки менеджером.'
    form.comment = ''
    form.rating = 5
    showForm.value = false

    if (inviteOrder.value) {
      inviteOrder.value = {
        ...inviteOrder.value,
        already_reviewed: true,
        existing_review_status: 'pending',
        existing_review_status_display: 'На модерации',
      }
    }
    if (authStore.isAuthenticated) {
      await loadEligibleOrders()
    }
  } catch (err) {
    submitError.value = extractApiError(err, 'Не удалось отправить отзыв. Попробуйте снова.')
  } finally {
    submitting.value = false
  }
}

function selectStarFilter(starVal) {
  ratingFilter.value = ratingFilter.value === starVal ? '' : starVal
}

watch([ratingFilter, sortOrder], () => {
  fetchReviews()
})

watch(selectedOrderId, () => {
  if (activeOrderForForm.value) {
    form.author_name = activeOrderForForm.value.suggested_author_name || form.author_name
    prefillFromOrder(activeOrderForForm.value)
  }
})

onMounted(async () => {
  await Promise.all([fetchReviews(), loadInviteIfPresent(), loadEligibleOrders()])
})
</script>

<template>
  <div class="max-w-6xl mx-auto px-3.5 sm:px-6 lg:px-8 py-6 sm:py-10 space-y-6 sm:space-y-8">
    <!-- Hero + Rating Summary -->
    <section
      class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-stone-900 via-stone-900 to-brand-950 text-white p-5 sm:p-8 lg:p-10 shadow-xl"
    >
      <div class="pointer-events-none absolute -right-16 -top-16 w-72 h-72 rounded-full bg-amber-400/10 blur-3xl" />
      <div class="pointer-events-none absolute -left-20 -bottom-20 w-72 h-72 rounded-full bg-brand-500/15 blur-3xl" />

      <div class="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-center">
        <!-- Title & Intro -->
        <div class="lg:col-span-5 space-y-3">
          <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 text-amber-300 text-xs font-medium">
            <Sparkles class="w-3.5 h-3.5" />
            Реальные отзывы покупателей
          </div>
          <h1 class="font-serif text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">
            Отзывы клиентов MEDINA MODA
          </h1>
          <p class="text-sm text-stone-300 leading-relaxed">
            Здесь собраны честные оценки и впечатления покупателей о наших товарах, качестве и доставке. Каждый отзыв привязан к реальному заказу.
          </p>

          <div class="pt-1 flex flex-wrap gap-2.5">
            <button
              type="button"
              class="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-amber-400 hover:bg-amber-300 text-stone-950 font-semibold text-sm shadow-md transition-colors"
              @click="handleOpenFormClick"
            >
              <Star class="w-4 h-4 fill-stone-950" />
              <span>Оставить отзыв</span>
            </button>
            <RouterLink
              to="/catalog"
              class="inline-flex items-center gap-1.5 px-4 py-3 rounded-2xl bg-white/10 hover:bg-white/15 text-white text-sm font-medium transition-colors"
            >
              В каталог
            </RouterLink>
          </div>
        </div>

        <!-- Rating Breakdown Card -->
        <div class="lg:col-span-7 rounded-2xl bg-white/[0.07] border border-white/10 backdrop-blur-md p-5 sm:p-6">
          <div class="grid grid-cols-1 sm:grid-cols-12 gap-5 items-center">
            <!-- Big Score -->
            <div class="sm:col-span-4 text-center sm:border-r sm:border-white/10 sm:pr-5 space-y-1.5">
              <div class="font-serif text-5xl font-bold tracking-tight text-white">
                {{ summary.total_count > 0 ? summary.average_rating.toFixed(1) : '5.0' }}
              </div>
              <div class="flex items-center justify-center gap-1">
                <Star
                  v-for="s in 5"
                  :key="s"
                  class="w-4 h-4"
                  :class="
                    s <= Math.round(summary.total_count > 0 ? summary.average_rating : 5)
                      ? 'text-amber-400 fill-amber-400'
                      : 'text-stone-600'
                  "
                />
              </div>
              <div class="text-xs text-stone-300">
                <template v-if="summary.total_count > 0">
                  На основе <strong>{{ summary.total_count }}</strong> отзывов
                </template>
                <template v-else>
                  Будьте первым, кто оставит отзыв!
                </template>
              </div>
            </div>

            <!-- 5..1 Progress Bars -->
            <div class="sm:col-span-8 space-y-2">
              <button
                v-for="star in [5, 4, 3, 2, 1]"
                :key="star"
                type="button"
                class="w-full flex items-center gap-2.5 text-xs group py-0.5 rounded-lg transition-colors"
                :class="ratingFilter === String(star) ? 'bg-white/10 px-2 -mx-2' : 'hover:opacity-90'"
                @click="selectStarFilter(String(star))"
              >
                <span class="w-8 text-right font-medium text-stone-200 flex items-center justify-end gap-0.5 shrink-0">
                  {{ star }}
                  <Star class="w-3 h-3 text-amber-400 fill-amber-400" />
                </span>
                <div class="flex-1 h-2 rounded-full bg-white/10 overflow-hidden">
                  <div
                    class="h-full rounded-full bg-gradient-to-r from-amber-400 to-amber-300 transition-all duration-300"
                    :style="{ width: `${starPercent(star)}%` }"
                  />
                </div>
                <span class="w-8 text-right font-mono text-stone-300 shrink-0">
                  {{ summary.distribution?.[String(star)] || 0 }}
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Invite error / Success banner -->
    <div
      v-if="inviteError"
      class="p-4 rounded-2xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300 flex items-start gap-2.5"
    >
      <AlertCircle class="w-5 h-5 shrink-0 mt-0.5" />
      <span>{{ inviteError }}</span>
    </div>

    <div
      v-if="submitSuccess"
      class="p-5 rounded-3xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900 text-emerald-900 dark:text-emerald-100 flex items-start gap-3 shadow-sm"
    >
      <CheckCircle2 class="w-6 h-6 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
      <div class="space-y-1">
        <div class="font-semibold text-base">Спасибо за ваш отзыв!</div>
        <p class="text-sm text-emerald-800 dark:text-emerald-200">{{ submitSuccess }}</p>
      </div>
    </div>

    <!-- Already reviewed via Telegram invite -->
    <div
      v-if="inviteOrder?.already_reviewed && !submitSuccess"
      class="p-5 rounded-3xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-sm text-amber-900 dark:text-amber-100 flex items-start gap-3"
    >
      <CheckCircle2 class="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
      <div>
        <div class="font-semibold">
          Отзыв по заказу {{ inviteOrder.order_number }} уже получен
        </div>
        <p class="text-xs text-amber-800/80 dark:text-amber-200/80 mt-0.5">
          Текущий статус: <strong>{{ inviteOrder.existing_review_status_display }}</strong>.
          Благодарим за вашу обратную связь!
        </p>
      </div>
    </div>

    <!-- Interactive Review Form Card -->
    <section
      v-if="showForm"
      class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg p-5 sm:p-7 space-y-5"
    >
      <div class="flex items-start justify-between gap-3">
        <div>
          <h2 class="font-serif text-xl sm:text-2xl font-semibold flex items-center gap-2">
            <MessageSquareHeart class="w-5 h-5 text-amber-500" />
            Поделитесь впечатлениями о заказе
          </h2>
          <p class="text-xs sm:text-sm text-stone-500 dark:text-stone-400 mt-1">
            После проверки менеджером ваш отзыв появится на странице «Отзывы клиентов».
          </p>
        </div>
        <button
          type="button"
          class="p-2 rounded-xl text-stone-400 hover:text-stone-700 dark:hover:text-stone-200 hover:bg-stone-100 dark:hover:bg-stone-800"
          @click="showForm = false"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <div v-if="inviteLoading || eligibleLoading" class="py-8 text-center text-stone-400">
        <Loader2 class="w-6 h-6 animate-spin mx-auto mb-2" />
        <p class="text-sm">Проверяем ваши заказы…</p>
      </div>

      <!-- No eligible orders notice -->
      <div
        v-else-if="!activeOrderForForm"
        class="p-5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 text-sm text-stone-600 dark:text-stone-300 space-y-2"
      >
        <div class="font-semibold text-stone-900 dark:text-stone-100 flex items-center gap-2">
          <Package class="w-4 h-4 text-brand-500" />
          Пока нет заказов, доступных для отзыва
        </div>
        <p class="text-xs leading-relaxed">
          Оставить отзыв можно после того, как ваш заказ перейдёт в статус <strong>«Отправлен»</strong> или <strong>«Доставлен»</strong> — по кнопке в сообщении Telegram или из раздела «Мои заказы».
        </p>
      </div>

      <!-- Actual Form -->
      <form v-else class="space-y-5" @submit.prevent="submitReview">
        <div
          v-if="submitError"
          class="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300 flex items-start gap-2"
        >
          <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" />
          <span>{{ submitError }}</span>
        </div>

        <!-- Order selector (if customer has multiple eligible orders) -->
        <div v-if="!inviteOrder && eligibleOrders.length > 1">
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1.5">
            Выберите заказ
          </label>
          <select
            v-model="selectedOrderId"
            class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
          >
            <option v-for="o in eligibleOrders" :key="o.order_id" :value="o.order_id">
              {{ o.order_number }} — {{ o.items?.[0]?.product_name || 'Заказ' }} ({{ o.status_display }})
            </option>
          </select>
        </div>

        <!-- Selected Order Badge -->
        <div class="p-3.5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200/80 dark:border-stone-800 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div>
            <span class="text-stone-500">Заказ:</span>
            <strong class="ml-1 font-mono text-stone-900 dark:text-stone-100">
              {{ activeOrderForForm.order_number }}
            </strong>
            <span v-if="activeOrderForForm.city" class="ml-2 text-stone-500">
              • {{ activeOrderForForm.city }}
            </span>
          </div>
          <span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 font-semibold">
            <ShieldCheck class="w-3.5 h-3.5" />
            Подтверждённая покупка
          </span>
        </div>

        <!-- Product selector if order had multiple distinct items -->
        <div v-if="activeOrderForForm.items?.length > 1">
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1.5">
            Товар из заказа
          </label>
          <select
            v-model="form.product_id"
            class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
          >
            <option v-for="item in activeOrderForForm.items" :key="item.product_id || item.product_article" :value="item.product_id || ''">
              {{ item.product_name }}
            </option>
          </select>
        </div>

        <!-- Interactive 5-Star Rating Picker -->
        <div class="space-y-2">
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300">
            Ваша оценка *
          </label>
          <div class="flex flex-wrap items-center gap-3">
            <div
              class="inline-flex items-center gap-1.5"
              @mouseleave="hoverRating = 0"
            >
              <button
                v-for="star in 5"
                :key="star"
                type="button"
                class="p-1 rounded-xl transition-transform hover:scale-110 active:scale-95 focus:outline-none"
                :aria-label="`Оценка ${star} из 5`"
                @mouseenter="hoverRating = star"
                @click="form.rating = star"
              >
                <Star
                  class="w-9 h-9 sm:w-10 sm:h-10 transition-colors"
                  :class="
                    star <= (hoverRating || form.rating)
                      ? 'text-amber-400 fill-amber-400 drop-shadow-sm'
                      : 'text-stone-300 dark:text-stone-700'
                  "
                />
              </button>
            </div>
            <span class="text-sm font-semibold text-amber-600 dark:text-amber-400">
              {{ activeRatingLabel }}
            </span>
          </div>
        </div>

        <!-- Author Name & Comment -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div class="sm:col-span-2">
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
              Как вас подписать
            </label>
            <input
              v-model="form.author_name"
              type="text"
              maxlength="120"
              placeholder="Например: Динара К."
              class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-base sm:text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            />
          </div>

          <div class="sm:col-span-2">
            <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
              Ваш отзыв (о товаре, качестве, доставке) *
            </label>
            <textarea
              v-model="form.comment"
              rows="4"
              required
              minlength="5"
              maxlength="2000"
              placeholder="Расскажите, понравился ли товар, как прошла доставка и обслуживание..."
              class="w-full px-3.5 py-3 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-base sm:text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none resize-y"
            />
            <div class="mt-1 text-right text-[11px] text-stone-400">
              {{ form.comment.length }} / 2000
            </div>
          </div>
        </div>

        <div class="flex flex-col sm:flex-row items-center gap-3">
          <button
            type="submit"
            :disabled="submitting"
            class="w-full sm:w-auto px-6 py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm inline-flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
          >
            <Loader2 v-if="submitting" class="w-4 h-4 animate-spin" />
            <Send v-else class="w-4 h-4" />
            <span>{{ submitting ? 'Отправляем…' : 'Отправить отзыв на модерацию' }}</span>
          </button>
          <span class="text-xs text-stone-500 dark:text-stone-400">
            Отзыв будет опубликован сразу после проверки менеджером.
          </span>
        </div>
      </form>
    </section>

    <!-- Filters & Sorting Bar -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div class="flex flex-nowrap overflow-x-auto no-scrollbar gap-2 pb-1 -mx-1 px-1">
        <button
          v-for="pill in [
            { value: '', label: 'Все отзывы' },
            { value: '5', label: '5 ★' },
            { value: '4', label: '4 ★' },
            { value: '3', label: '3 ★' },
            { value: '1,2', label: '1–2 ★' },
          ]"
          :key="pill.value || 'all'"
          type="button"
          class="shrink-0 px-3.5 py-2 rounded-full text-xs sm:text-sm font-medium transition-colors border"
          :class="
            ratingFilter === pill.value
              ? 'bg-stone-900 dark:bg-brand-600 text-white border-stone-900 dark:border-brand-600 shadow-sm'
              : 'bg-white dark:bg-stone-900 text-stone-700 dark:text-stone-300 border-stone-200 dark:border-stone-800 hover:bg-stone-100 dark:hover:bg-stone-800'
          "
          @click="ratingFilter = pill.value"
        >
          {{ pill.label }}
        </button>
      </div>

      <select
        v-model="sortOrder"
        class="self-start sm:self-auto px-3.5 py-2 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 text-xs sm:text-sm font-medium focus:ring-2 focus:ring-brand-500 focus:outline-none"
      >
        <option value="newest">Сначала новые</option>
        <option value="highest">Сначала с высокой оценкой</option>
        <option value="lowest">Сначала с низкой оценкой</option>
      </select>
    </div>

    <!-- Reviews Grid -->
    <div v-if="loading" class="py-16 text-center text-stone-400">
      <Loader2 class="w-7 h-7 animate-spin mx-auto mb-2" />
      <p class="text-sm">Загружаем отзывы…</p>
    </div>

    <div
      v-else-if="!reviews.length"
      class="rounded-3xl bg-white dark:bg-stone-900 border border-dashed border-stone-300 dark:border-stone-800 p-10 sm:p-14 text-center space-y-3"
    >
      <div class="w-14 h-14 mx-auto rounded-2xl bg-amber-50 dark:bg-amber-950/40 text-amber-500 flex items-center justify-center">
        <Star class="w-7 h-7" />
      </div>
      <h3 class="font-serif text-xl font-semibold text-stone-900 dark:text-stone-100">
        {{ ratingFilter ? 'По выбранной оценке отзывов пока нет' : 'Пока нет опубликованных отзывов' }}
      </h3>
      <p class="text-sm text-stone-500 dark:text-stone-400 max-w-md mx-auto">
        {{
          ratingFilter
            ? 'Попробуйте выбрать другой фильтр или посмотреть все отзывы.'
            : 'Оформите заказ и поделитесь своими впечатлениями после его отправки — ваш отзыв поможет другим покупателям!'
        }}
      </p>
      <button
        v-if="ratingFilter"
        type="button"
        class="inline-flex items-center px-4 py-2 rounded-xl bg-stone-900 dark:bg-brand-600 text-white text-xs font-semibold"
        @click="ratingFilter = ''"
      >
        Показать все отзывы
      </button>
    </div>

    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-5">
      <article
        v-for="rev in reviews"
        :key="rev.id"
        class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-sm hover:shadow-md transition-shadow p-5 sm:p-6 flex flex-col justify-between gap-4"
      >
        <div class="space-y-3.5">
          <!-- Author header -->
          <div class="flex items-start justify-between gap-3">
            <div class="flex items-center gap-3 min-w-0">
              <div
                class="w-11 h-11 rounded-2xl bg-gradient-to-br from-brand-500 to-stone-800 text-white font-serif font-bold text-sm flex items-center justify-center shrink-0 shadow-sm"
              >
                {{ getInitials(rev.author_name) }}
              </div>
              <div class="min-w-0">
                <div class="font-semibold text-stone-900 dark:text-stone-100 truncate">
                  {{ rev.author_name }}
                </div>
                <div class="flex items-center gap-2 text-xs text-stone-500 dark:text-stone-400">
                  <span v-if="rev.author_city" class="inline-flex items-center gap-0.5">
                    <MapPin class="w-3 h-3" />
                    {{ rev.author_city }}
                  </span>
                  <span>{{ formatDateTime(rev.created_at) }}</span>
                </div>
              </div>
            </div>

            <!-- Stars -->
            <div class="flex items-center gap-0.5 shrink-0 pt-0.5">
              <Star
                v-for="s in 5"
                :key="s"
                class="w-4 h-4"
                :class="
                  s <= rev.rating
                    ? 'text-amber-400 fill-amber-400'
                    : 'text-stone-200 dark:text-stone-700'
                "
              />
            </div>
          </div>

          <!-- Verified purchase & product chip -->
          <div class="flex flex-wrap items-center gap-2 text-[11px]">
            <span
              v-if="rev.is_verified_purchase"
              class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200/70 dark:border-emerald-900 font-semibold"
            >
              <ShieldCheck class="w-3 h-3" />
              Подтверждённая покупка
            </span>
            <span
              v-if="rev.product_name"
              class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 font-medium"
            >
              <Package class="w-3 h-3 text-brand-500" />
              {{ rev.product_name }}
            </span>
          </div>

          <!-- Review text -->
          <p class="text-sm text-stone-700 dark:text-stone-200 leading-relaxed whitespace-pre-line">
            {{ rev.comment }}
          </p>
        </div>

        <!-- Official Store Reply -->
        <div
          v-if="rev.admin_reply"
          class="p-3.5 rounded-2xl bg-brand-50/70 dark:bg-brand-950/30 border border-brand-200/60 dark:border-brand-900/50 text-xs space-y-1"
        >
          <div class="font-semibold text-brand-800 dark:text-brand-300 flex items-center justify-between gap-2">
            <span>Ответ MEDINA MODA</span>
            <span v-if="rev.admin_replied_at" class="font-normal text-[11px] text-stone-500">
              {{ formatDateTime(rev.admin_replied_at) }}
            </span>
          </div>
          <p class="text-stone-700 dark:text-stone-300 leading-relaxed whitespace-pre-line">
            {{ rev.admin_reply }}
          </p>
        </div>
      </article>
    </div>
  </div>
</template>
