<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Minus,
  Plus,
  Send,
  ShieldCheck,
  ShoppingBag,
  Star,
  Truck,
  X,
  ZoomIn,
} from 'lucide-vue-next'

import { api } from '@/api/client'
import ProductImage from '@/components/ProductImage.vue'
import SocialLinks from '@/components/SocialLinks.vue'
import { useCatalogStore } from '@/stores/catalog'
import { formatPrice } from '@/utils/format'

const catalogStore = useCatalogStore()

const props = defineProps({
  product: { type: Object, required: true },
})

const emit = defineEmits(['add-to-cart'])

const activeImageIdx = ref(0)
const lightboxOpen = ref(false)
const selectedColor = ref('')
const selectedSize = ref('')
const quantity = ref(1)
const reviewSummary = ref({ average_rating: 0, total_count: 0 })

onMounted(async () => {
  try {
    const data = await api.get('/reviews/')
    if (data?.summary) {
      reviewSummary.value = data.summary
    }
  } catch {
    // Ignore optional reviews badge error
  }
})

// Native touch swipe support for gallery & lightbox on smartphones
let touchStartX = 0
let touchStartY = 0

function onTouchStart(e) {
  if (!e.touches?.length) return
  touchStartX = e.touches[0].clientX
  touchStartY = e.touches[0].clientY
}

function onTouchEnd(e) {
  if (!e.changedTouches?.length) return
  const dx = e.changedTouches[0].clientX - touchStartX
  const dy = e.changedTouches[0].clientY - touchStartY
  // Only trigger horizontal swipe if movement is clearly horizontal
  if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.2) {
    if (dx < 0) nextImage()
    else prevImage()
  }
}

watch(lightboxOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

onBeforeUnmount(() => {
  if (lightboxOpen.value) {
    document.body.style.overflow = ''
  }
})

const allImages = computed(() => {
  const list = []
  if (props.product.resolved_image_url) {
    list.push({
      id: 'cover',
      url: props.product.resolved_image_url,
      caption: props.product.name,
    })
  }
  for (const img of props.product.gallery_images || []) {
    if (img.resolved_image_url) {
      list.push({
        id: img.id,
        url: img.resolved_image_url,
        caption: img.caption || props.product.name,
      })
    }
  }
  return list
})

const currentImage = computed(() => allImages.value[activeImageIdx.value] || null)
const isOutOfStock = computed(() => Number(props.product.stock_quantity || 0) <= 0)
const maxQty = computed(() => Math.max(1, Number(props.product.stock_quantity || 1)))

const descriptionBlocks = computed(() => {
  const raw = (props.product.description || '').trim()
  if (!raw) return []
  return raw
    .split(/\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean)
    .map((block) => {
      const lines = block.split('\n').map((l) => l.trim()).filter(Boolean)
      if (lines.length > 1 && lines[0].endsWith(':')) {
        return { heading: lines[0].slice(0, -1), lines: lines.slice(1) }
      }
      return { heading: '', lines }
    })
})

watch(
  () => props.product,
  (prod) => {
    activeImageIdx.value = 0
    selectedColor.value = prod?.available_colors?.[0] || ''
    selectedSize.value = prod?.available_sizes?.[0] || ''
    quantity.value = 1
  },
  { immediate: true },
)

function prevImage() {
  if (!allImages.value.length) return
  activeImageIdx.value = (activeImageIdx.value - 1 + allImages.value.length) % allImages.value.length
}

function nextImage() {
  if (!allImages.value.length) return
  activeImageIdx.value = (activeImageIdx.value + 1) % allImages.value.length
}

function openSlideInLightbox(idx) {
  activeImageIdx.value = idx
  lightboxOpen.value = true
}

function submitAdd(openCartAfter = false) {
  if (isOutOfStock.value) return
  emit('add-to-cart', {
    product: props.product,
    quantity: quantity.value,
    selectedColor: selectedColor.value,
    selectedSize: selectedSize.value,
    openCartAfter,
  })
}
</script>

<template>
  <div class="space-y-6 sm:space-y-8">
    <!-- Hero Flagship Product Card -->
    <section
      class="rounded-2xl sm:rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg overflow-hidden"
    >
      <div class="grid grid-cols-1 lg:grid-cols-12">
        <!-- Gallery Column (swipeable on mobile) -->
        <div class="lg:col-span-6 p-3 sm:p-6 bg-stone-50/70 dark:bg-stone-950/60 flex flex-col gap-3">
          <div
            class="relative aspect-[4/3] sm:aspect-square rounded-2xl overflow-hidden bg-stone-100 dark:bg-stone-900 border border-stone-200/60 dark:border-stone-800 select-none touch-pan-y"
            @touchstart.passive="onTouchStart"
            @touchend.passive="onTouchEnd"
          >
            <button
              type="button"
              class="w-full h-full focus:outline-none"
              @click="lightboxOpen = true"
            >
              <ProductImage
                :src="currentImage?.url || ''"
                :alt="currentImage?.caption || product.name"
                img-class="w-full h-full object-contain bg-stone-100 dark:bg-stone-900"
              />
            </button>

            <!-- Slide counter badge on mobile -->
            <span
              v-if="allImages.length > 1"
              class="absolute top-3 left-3 px-2.5 py-1 rounded-full bg-black/60 backdrop-blur-sm text-white text-[11px] font-medium"
            >
              {{ activeImageIdx + 1 }} / {{ allImages.length }}
            </span>

            <button
              type="button"
              class="absolute top-3 right-3 w-10 h-10 rounded-full bg-white/90 dark:bg-stone-900/90 text-stone-700 dark:text-stone-200 shadow inline-flex items-center justify-center active:scale-95 transition-transform"
              title="Увеличить"
              @click="lightboxOpen = true"
            >
              <ZoomIn class="w-4 h-4" />
            </button>

            <template v-if="allImages.length > 1">
              <button
                type="button"
                class="absolute left-2.5 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-white/90 dark:bg-stone-900/90 text-stone-800 dark:text-stone-100 shadow inline-flex items-center justify-center active:scale-95 transition-transform"
                aria-label="Предыдущее фото"
                @click="prevImage"
              >
                <ChevronLeft class="w-5 h-5" />
              </button>
              <button
                type="button"
                class="absolute right-2.5 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-white/90 dark:bg-stone-900/90 text-stone-800 dark:text-stone-100 shadow inline-flex items-center justify-center active:scale-95 transition-transform"
                aria-label="Следующее фото"
                @click="nextImage"
              >
                <ChevronRight class="w-5 h-5" />
              </button>
            </template>

            <div
              v-if="currentImage?.caption && activeImageIdx > 0"
              class="absolute inset-x-0 bottom-0 px-3 py-2 bg-black/65 backdrop-blur-sm text-white text-[11px] sm:text-xs text-center line-clamp-2"
            >
              {{ currentImage.caption }}
            </div>
          </div>

          <!-- Thumbnail strip -->
          <div v-if="allImages.length > 1" class="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            <button
              v-for="(img, idx) in allImages"
              :key="img.id"
              type="button"
              class="shrink-0 w-14 h-14 sm:w-20 sm:h-20 rounded-xl overflow-hidden border-2 transition-all bg-stone-100 dark:bg-stone-800"
              :class="
                idx === activeImageIdx
                  ? 'border-brand-500 ring-2 ring-brand-500/30'
                  : 'border-transparent opacity-70 hover:opacity-100'
              "
              @click="activeImageIdx = idx"
            >
              <img :src="img.url" :alt="img.caption" class="w-full h-full object-cover" loading="lazy" />
            </button>
          </div>
        </div>

        <!-- Purchase Info Column -->
        <div class="lg:col-span-6 p-4 sm:p-8 flex flex-col justify-between gap-5 sm:gap-6">
          <div class="space-y-3.5 sm:space-y-4">
            <div class="flex items-center gap-2 flex-wrap">
              <span
                v-if="product.category_name"
                class="px-2.5 py-1 rounded-full text-xs font-semibold bg-brand-100 dark:bg-brand-900/40 text-brand-800 dark:text-brand-300"
              >
                {{ product.category_name }}
              </span>
              <span class="text-xs uppercase tracking-wider text-stone-400 dark:text-stone-500">
                Арт. {{ product.article }}
              </span>
              <span
                v-if="isOutOfStock"
                class="ml-auto px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300"
              >
                Нет в наличии
              </span>
              <span
                v-else
                class="ml-auto inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300"
              >
                <CheckCircle2 class="w-3.5 h-3.5" />
                В наличии: {{ product.stock_quantity }} шт.
              </span>
            </div>

            <h1 class="font-serif text-xl sm:text-3xl font-semibold text-stone-900 dark:text-stone-50 leading-snug">
              {{ product.name }}
            </h1>

            <RouterLink
              v-if="reviewSummary.total_count > 0"
              to="/reviews"
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-amber-50 dark:bg-amber-950/40 border border-amber-200/80 dark:border-amber-900 text-xs font-semibold text-amber-800 dark:text-amber-300 hover:bg-amber-100 dark:hover:bg-amber-900/60 transition-colors"
            >
              <Star class="w-3.5 h-3.5 text-amber-400 fill-amber-400" />
              <span>{{ reviewSummary.average_rating.toFixed(1) }}</span>
              <span class="text-stone-500 dark:text-stone-400 font-normal">
                • {{ reviewSummary.total_count }} отзывов →
              </span>
            </RouterLink>

            <div class="flex items-baseline gap-2.5 flex-wrap">
              <span class="text-2xl sm:text-4xl font-bold text-stone-900 dark:text-white">
                {{ formatPrice(product.price) }}
              </span>
              <span class="text-xs text-stone-500 dark:text-stone-400">за 1 упаковку / курс</span>
            </div>

            <p
              v-if="descriptionBlocks.length"
              class="text-sm sm:text-base text-stone-600 dark:text-stone-300 leading-relaxed"
            >
              {{ descriptionBlocks[0].lines.join(' ') }}
            </p>

            <!-- Optional Color / Size selectors -->
            <div v-if="product.available_colors?.length" class="pt-1">
              <label class="block text-xs font-semibold uppercase tracking-wider text-stone-500 mb-2">Цвет</label>
              <div class="flex flex-wrap gap-2">
                <button
                  v-for="color in product.available_colors"
                  :key="color"
                  type="button"
                  class="min-h-[40px] px-3.5 py-2 rounded-xl text-sm border transition-all"
                  :class="
                    selectedColor === color
                      ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white font-medium'
                      : 'border-stone-200 dark:border-stone-700 text-stone-700 dark:text-stone-300'
                  "
                  @click="selectedColor = color"
                >
                  {{ color }}
                </button>
              </div>
            </div>

            <div v-if="product.available_sizes?.length" class="pt-1">
              <label class="block text-xs font-semibold uppercase tracking-wider text-stone-500 mb-2">Размер</label>
              <div class="flex flex-wrap gap-2">
                <button
                  v-for="size in product.available_sizes"
                  :key="size"
                  type="button"
                  class="min-w-[44px] min-h-[40px] px-3 py-2 rounded-xl text-sm border transition-all"
                  :class="
                    selectedSize === size
                      ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white font-medium'
                      : 'border-stone-200 dark:border-stone-700 text-stone-700 dark:text-stone-300'
                  "
                  @click="selectedSize = size"
                >
                  {{ size }}
                </button>
              </div>
            </div>
          </div>

          <!-- Action Controls -->
          <div class="space-y-4">
            <div class="flex items-center gap-2.5 sm:gap-3">
              <div
                v-if="!isOutOfStock"
                class="inline-flex items-center rounded-2xl border border-stone-200 dark:border-stone-700 bg-stone-50 dark:bg-stone-950 shrink-0"
              >
                <button
                  type="button"
                  class="w-11 h-12 inline-flex items-center justify-center text-stone-600 dark:text-stone-300 hover:text-stone-900 disabled:opacity-40"
                  :disabled="quantity <= 1"
                  aria-label="Уменьшить количество"
                  @click="quantity = Math.max(1, quantity - 1)"
                >
                  <Minus class="w-4 h-4" />
                </button>
                <span class="w-8 text-center font-semibold text-sm sm:text-base">{{ quantity }}</span>
                <button
                  type="button"
                  class="w-11 h-12 inline-flex items-center justify-center text-stone-600 dark:text-stone-300 hover:text-stone-900 disabled:opacity-40"
                  :disabled="quantity >= maxQty"
                  aria-label="Увеличить количество"
                  @click="quantity = Math.min(maxQty, quantity + 1)"
                >
                  <Plus class="w-4 h-4" />
                </button>
              </div>

              <button
                type="button"
                :disabled="isOutOfStock"
                class="flex-1 h-12 px-4 sm:px-6 rounded-2xl text-sm sm:text-base font-semibold inline-flex items-center justify-center gap-2 transition-colors shadow-sm active:scale-[0.99]"
                :class="
                  isOutOfStock
                    ? 'bg-stone-200 dark:bg-stone-800 text-stone-400 cursor-not-allowed'
                    : 'bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white'
                "
                @click="submitAdd(true)"
              >
                <ShoppingBag class="w-5 h-5 shrink-0" />
                <span class="truncate">{{ isOutOfStock ? 'Нет в наличии' : `Заказать • ${formatPrice(product.price * quantity)}` }}</span>
              </button>
            </div>

            <!-- Trust highlights -->
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 border-t border-stone-100 dark:border-stone-800 text-xs text-stone-600 dark:text-stone-400">
              <div class="flex items-center gap-2 p-2.5 rounded-xl bg-stone-50 dark:bg-stone-950">
                <Truck class="w-4 h-4 text-brand-600 dark:text-brand-400 shrink-0" />
                <span>Доставка по всему Казахстану</span>
              </div>
              <div
                class="flex items-center gap-2 p-2.5 rounded-xl bg-stone-50 dark:bg-stone-950"
                :title="catalogStore.formattedPickupAddress"
              >
                <MapPin class="w-4 h-4 text-brand-600 dark:text-brand-400 shrink-0" />
                <span>Самовывоз ({{ catalogStore.pickupAddress.city }}) — 0 ₸</span>
              </div>
              <div class="flex items-center gap-2 p-2.5 rounded-xl bg-stone-50 dark:bg-stone-950">
                <Send class="w-4 h-4 text-sky-600 dark:text-sky-400 shrink-0" />
                <span>Статус заказа в Telegram</span>
              </div>
            </div>

            <!-- Social & WhatsApp links (shown only if configured in Admin) -->
            <SocialLinks variant="pills" title="Связь и соцсети MEDINA MODA:" />
          </div>
        </div>
      </div>
    </section>

    <!-- Detailed Product Information Blocks -->
    <section v-if="descriptionBlocks.length > 1" class="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-5">
      <article
        v-for="(block, idx) in descriptionBlocks.slice(1)"
        :key="idx"
        class="p-4 sm:p-6 rounded-2xl sm:rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-sm space-y-2"
      >
        <h2
          v-if="block.heading"
          class="font-serif text-base sm:text-lg font-semibold text-stone-900 dark:text-stone-50 flex items-center gap-2"
        >
          <ShieldCheck class="w-4 h-4 text-brand-600 dark:text-brand-400 shrink-0" />
          {{ block.heading }}
        </h2>
        <div class="space-y-1.5 text-sm text-stone-600 dark:text-stone-300 leading-relaxed">
          <p v-for="(line, lIdx) in block.lines" :key="lIdx">{{ line }}</p>
        </div>
      </article>
    </section>

    <!-- Full Infographic & Certificate Gallery -->
    <section v-if="allImages.length > 2" class="space-y-3 sm:space-y-4">
      <div>
        <h2 class="font-serif text-xl sm:text-2xl font-semibold">Подробные карточки и сертификат</h2>
        <p class="text-xs sm:text-sm text-stone-500 dark:text-stone-400">
          Нажмите на любое изображение, чтобы открыть и листать на весь экран
        </p>
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4">
        <button
          v-for="(img, idx) in allImages.slice(1)"
          :key="img.id"
          type="button"
          class="group rounded-2xl overflow-hidden bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-sm hover:shadow-md transition-all text-left flex flex-col"
          @click="openSlideInLightbox(idx + 1)"
        >
          <div class="aspect-[3/4] w-full overflow-hidden bg-stone-100 dark:bg-stone-800">
            <img
              :src="img.url"
              :alt="img.caption"
              class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
              loading="lazy"
            />
          </div>
          <div class="p-2.5 sm:p-3 text-[11px] sm:text-xs font-medium text-stone-700 dark:text-stone-300 line-clamp-2">
            {{ img.caption }}
          </div>
        </button>
      </div>
    </section>

    <!-- Mobile Sticky Bottom Buy Bar (always accessible while scrolling on phones) -->
    <div
      class="lg:hidden fixed bottom-0 inset-x-0 z-30 border-t border-stone-200 dark:border-stone-800 bg-white/95 dark:bg-stone-950/95 backdrop-blur-md px-4 pt-2.5 pb-[calc(0.65rem+env(safe-area-inset-bottom))] shadow-[0_-4px_20px_rgba(0,0,0,0.08)]"
    >
      <div class="flex items-center justify-between gap-3 max-w-lg mx-auto">
        <div class="min-w-0">
          <div class="text-[11px] text-stone-500 dark:text-stone-400 truncate">{{ product.name }}</div>
          <div class="text-base font-bold text-stone-900 dark:text-white">
            {{ formatPrice(product.price * quantity) }}
            <span v-if="quantity > 1" class="text-xs font-normal text-stone-400">({{ quantity }} шт.)</span>
          </div>
        </div>
        <button
          type="button"
          :disabled="isOutOfStock"
          class="shrink-0 h-11 px-5 rounded-xl text-sm font-semibold inline-flex items-center justify-center gap-2 transition-colors shadow-sm"
          :class="
            isOutOfStock
              ? 'bg-stone-200 dark:bg-stone-800 text-stone-400 cursor-not-allowed'
              : 'bg-stone-900 dark:bg-brand-600 active:scale-95 text-white'
          "
          @click="submitAdd(true)"
        >
          <ShoppingBag class="w-4 h-4" />
          <span>{{ isOutOfStock ? 'Нет в наличии' : 'Заказать' }}</span>
        </button>
      </div>
    </div>

    <!-- Fullscreen Swipeable Lightbox -->
    <Teleport to="body">
      <div
        v-if="lightboxOpen && currentImage"
        class="fixed inset-0 z-50 bg-black/95 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6 select-none"
        @click.self="lightboxOpen = false"
        @touchstart.passive="onTouchStart"
        @touchend.passive="onTouchEnd"
      >
        <button
          type="button"
          class="absolute top-3 right-3 sm:top-5 sm:right-5 w-11 h-11 rounded-full bg-white/15 hover:bg-white/25 text-white inline-flex items-center justify-center"
          aria-label="Закрыть"
          @click="lightboxOpen = false"
        >
          <X class="w-6 h-6" />
        </button>

        <button
          v-if="allImages.length > 1"
          type="button"
          class="absolute left-2 sm:left-6 w-11 h-11 rounded-full bg-white/15 hover:bg-white/25 text-white inline-flex items-center justify-center"
          aria-label="Предыдущее"
          @click="prevImage"
        >
          <ChevronLeft class="w-6 h-6" />
        </button>

        <div class="max-w-4xl max-h-[88dvh] flex flex-col items-center gap-3 px-8 sm:px-14">
          <img
            :src="currentImage.url"
            :alt="currentImage.caption"
            class="max-h-[78dvh] max-w-full object-contain rounded-xl shadow-2xl"
          />
          <p v-if="currentImage.caption" class="text-xs sm:text-sm text-stone-200 text-center">
            {{ currentImage.caption }} ({{ activeImageIdx + 1 }} / {{ allImages.length }})
          </p>
        </div>

        <button
          v-if="allImages.length > 1"
          type="button"
          class="absolute right-2 sm:right-6 w-11 h-11 rounded-full bg-white/15 hover:bg-white/25 text-white inline-flex items-center justify-center"
          aria-label="Следующее"
          @click="nextImage"
        >
          <ChevronRight class="w-6 h-6" />
        </button>
      </div>
    </Teleport>
  </div>
</template>
