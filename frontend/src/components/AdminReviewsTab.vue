<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Loader2,
  MessageSquareText,
  Package,
  RefreshCw,
  Save,
  Star,
  Trash2,
  X,
  XCircle,
} from 'lucide-vue-next'

import { adminApi } from '@/api/client'
import { extractApiError, formatDateTime } from '@/utils/format'

const props = defineProps({
  isSuperuser: { type: Boolean, default: false },
})

const emit = defineEmits(['unauthorized', 'counts-updated'])

const FILTER_TABS = [
  { value: 'pending', label: 'На модерации' },
  { value: 'approved', label: 'Одобренные' },
  { value: 'rejected', label: 'Отклонённые' },
  { value: 'all', label: 'Все' },
]

const statusFilter = ref('pending')
const loading = ref(false)
const reviews = ref([])
const counts = ref({ pending: 0, approved: 0, rejected: 0, all: 0 })
const feedback = ref({ type: '', message: '' })
const busyIds = ref(new Set())
const replyDrafts = reactive({})

function statusBadgeClass(st) {
  if (st === 'approved') {
    return 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300'
  }
  if (st === 'rejected') {
    return 'bg-red-100 dark:bg-red-950/60 text-red-700 dark:text-red-300'
  }
  return 'bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300'
}

async function fetchReviews() {
  loading.value = true
  try {
    const data = await adminApi.get(`/admin/reviews/?status=${encodeURIComponent(statusFilter.value)}`)
    reviews.value = Array.isArray(data.results) ? data.results : []
    if (data.counts) {
      counts.value = { ...counts.value, ...data.counts }
      emit('counts-updated', counts.value)
    }
    for (const r of reviews.value) {
      replyDrafts[r.id] = r.admin_reply || ''
    }
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      emit('unauthorized')
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось загрузить отзывы.'),
    }
  } finally {
    loading.value = false
  }
}

async function moderateReview(review, newStatus = null, saveReplyOnly = false) {
  feedback.value = { type: '', message: '' }
  const nextBusy = new Set(busyIds.value)
  nextBusy.add(review.id)
  busyIds.value = nextBusy

  try {
    const payload = {
      admin_reply: String(replyDrafts[review.id] ?? '').trim(),
    }
    if (newStatus && !saveReplyOnly) {
      payload.moderation_status = newStatus
    }
    const updated = await adminApi.patch(`/admin/reviews/${review.id}/`, payload)

    if (saveReplyOnly) {
      feedback.value = { type: 'success', message: `Ответ магазина на отзыв «${updated.author_name}» сохранён.` }
    } else if (newStatus === 'approved') {
      feedback.value = { type: 'success', message: `Отзыв «${updated.author_name}» одобрен и опубликован на странице /reviews.` }
    } else if (newStatus === 'rejected') {
      feedback.value = { type: 'success', message: `Отзыв «${updated.author_name}» отклонён и скрыт с сайта.` }
    }

    await fetchReviews()
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      emit('unauthorized')
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось обновить отзыв.'),
    }
  } finally {
    const next = new Set(busyIds.value)
    next.delete(review.id)
    busyIds.value = next
  }
}

async function deleteReview(review) {
  if (!window.confirm(`Удалить отзыв от «${review.author_name}» навсегда?`)) return
  feedback.value = { type: '', message: '' }
  try {
    await adminApi.delete(`/admin/reviews/${review.id}/`)
    feedback.value = { type: 'success', message: `Отзыв «${review.author_name}» удалён.` }
    await fetchReviews()
  } catch (err) {
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось удалить отзыв.'),
    }
  }
}

watch(statusFilter, () => {
  fetchReviews()
})

onMounted(() => {
  fetchReviews()
})
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="font-serif text-lg font-semibold flex items-center gap-2">
          <MessageSquareText class="w-5 h-5 text-amber-500" />
          Модерация отзывов клиентов
        </h2>
        <p class="text-xs text-stone-500 dark:text-stone-400">
          Новые отзывы клиентов попадают сюда — на странице <a href="/reviews" target="_blank" class="underline text-brand-600 dark:text-brand-400">/reviews</a> отображаются только одобренные.
        </p>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-stone-200 dark:border-stone-700 text-xs font-medium hover:bg-stone-100 dark:hover:bg-stone-800"
        @click="fetchReviews"
      >
        <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />
        Обновить
      </button>
    </div>

    <!-- Feedback -->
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
      <button type="button" class="opacity-70 hover:opacity-100" @click="feedback.message = ''">
        <X class="w-4 h-4" />
      </button>
    </div>

    <!-- Status filter tabs -->
    <div class="flex flex-nowrap overflow-x-auto no-scrollbar gap-1.5 pb-1 -mx-1 px-1">
      <button
        v-for="tab in FILTER_TABS"
        :key="tab.value"
        type="button"
        class="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium transition-colors border"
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
          :class="
            statusFilter === tab.value
              ? 'bg-white/20'
              : tab.value === 'pending' && counts.pending > 0
                ? 'bg-amber-500 text-white font-bold'
                : 'bg-stone-200/80 dark:bg-stone-800'
          "
        >
          {{ counts[tab.value] ?? 0 }}
        </span>
      </button>
    </div>

    <div v-if="loading && !reviews.length" class="py-12 text-center text-stone-400">
      <Loader2 class="w-6 h-6 animate-spin mx-auto mb-2" />
      <p class="text-sm">Загружаем отзывы…</p>
    </div>

    <div
      v-else-if="!reviews.length"
      class="p-8 rounded-2xl border border-dashed border-stone-300 dark:border-stone-700 text-center text-sm text-stone-500"
    >
      {{
        statusFilter === 'pending'
          ? 'Нет отзывов, ожидающих модерации.'
          : 'Отзывов в этой категории пока нет.'
      }}
    </div>

    <!-- Reviews list -->
    <div v-else class="space-y-4">
      <article
        v-for="rev in reviews"
        :key="rev.id"
        class="p-4 sm:p-5 rounded-2xl border border-stone-200 dark:border-stone-800 bg-stone-50/70 dark:bg-stone-950/60 space-y-3.5"
      >
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div class="space-y-1">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="font-semibold text-sm text-stone-900 dark:text-stone-100">
                {{ rev.author_name }}
              </span>
              <span
                class="px-2 py-0.5 rounded-full text-[11px] font-semibold"
                :class="statusBadgeClass(rev.moderation_status)"
              >
                {{ rev.moderation_status_display }}
              </span>
              <div class="flex items-center gap-0.5">
                <Star
                  v-for="s in 5"
                  :key="s"
                  class="w-3.5 h-3.5"
                  :class="s <= rev.rating ? 'text-amber-400 fill-amber-400' : 'text-stone-300 dark:text-stone-700'"
                />
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-stone-500 dark:text-stone-400">
              <span v-if="rev.order_number" class="font-mono font-medium text-stone-700 dark:text-stone-300">
                Заказ {{ rev.order_number }}
              </span>
              <span v-if="rev.customer_phone" class="font-mono">{{ rev.customer_phone }}</span>
              <span v-if="rev.author_city">{{ rev.author_city }}</span>
              <span>{{ formatDateTime(rev.created_at) }}</span>
              <span v-if="rev.moderated_by">• Модератор: {{ rev.moderated_by }}</span>
            </div>
          </div>

          <span
            v-if="rev.product_name"
            class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 text-[11px] font-medium text-stone-700 dark:text-stone-300"
          >
            <Package class="w-3 h-3 text-brand-500" />
            {{ rev.product_name }}
          </span>
        </div>

        <!-- Review Comment -->
        <p class="p-3.5 rounded-xl bg-white dark:bg-stone-900 border border-stone-200/70 dark:border-stone-800 text-sm text-stone-800 dark:text-stone-200 whitespace-pre-line leading-relaxed">
          {{ rev.comment }}
        </p>

        <!-- Official Store Reply Input -->
        <div class="space-y-1.5">
          <label class="block text-[11px] font-medium text-stone-500 dark:text-stone-400">
            Ответ магазина (необязательно — отобразится под отзывом на сайте)
          </label>
          <textarea
            v-model="replyDrafts[rev.id]"
            rows="2"
            placeholder="Например: Спасибо за тёплый отзыв! Будем рады видеть вас снова в MEDINA MODA."
            class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-xs sm:text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none resize-y"
          />
        </div>

        <!-- Moderation Actions -->
        <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div class="flex flex-wrap items-center gap-2">
            <button
              v-if="rev.moderation_status !== 'approved'"
              type="button"
              :disabled="busyIds.has(rev.id)"
              class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-50 transition-colors"
              @click="moderateReview(rev, 'approved')"
            >
              <Check class="w-3.5 h-3.5" />
              Одобрить и опубликовать
            </button>

            <button
              v-if="rev.moderation_status !== 'rejected'"
              type="button"
              :disabled="busyIds.has(rev.id)"
              class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-red-200 dark:border-red-900/60 bg-red-50 dark:bg-red-950/30 text-red-700 dark:text-red-300 hover:bg-red-100 dark:hover:bg-red-950/60 text-xs font-semibold disabled:opacity-50 transition-colors"
              @click="moderateReview(rev, 'rejected')"
            >
              <XCircle class="w-3.5 h-3.5" />
              Отклонить / Скрыть
            </button>

            <button
              type="button"
              :disabled="busyIds.has(rev.id)"
              class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 hover:bg-stone-100 dark:hover:bg-stone-800 text-xs font-medium disabled:opacity-50 transition-colors"
              @click="moderateReview(rev, null, true)"
            >
              <Save class="w-3.5 h-3.5" />
              Сохранить ответ
            </button>
          </div>

          <button
            v-if="isSuperuser"
            type="button"
            class="p-2 rounded-xl border border-red-200 dark:border-red-900/60 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40"
            title="Удалить отзыв навсегда"
            @click="deleteReview(rev)"
          >
            <Trash2 class="w-3.5 h-3.5" />
          </button>
        </div>
      </article>
    </div>
  </section>
</template>
