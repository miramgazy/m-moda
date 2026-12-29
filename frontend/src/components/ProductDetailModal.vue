<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Minus, Plus, ShoppingBag, X } from 'lucide-vue-next'

import ProductImage from '@/components/ProductImage.vue'
import { formatPrice } from '@/utils/format'

const props = defineProps({
  product: { type: Object, default: null },
})

const emit = defineEmits(['close', 'add-to-cart'])

const selectedColor = ref('')
const selectedSize = ref('')
const quantity = ref(1)
const activeImageIdx = ref(0)

const allImages = computed(() => {
  if (!props.product) return []
  const list = []
  if (props.product.resolved_image_url) {
    list.push({ id: 'cover', url: props.product.resolved_image_url, caption: props.product.name })
  }
  for (const img of props.product.gallery_images || []) {
    if (img.resolved_image_url) {
      list.push({ id: img.id, url: img.resolved_image_url, caption: img.caption || props.product.name })
    }
  }
  return list
})

const currentImageUrl = computed(
  () => allImages.value[activeImageIdx.value]?.url || props.product?.resolved_image_url || '',
)

const isOutOfStock = computed(() => !props.product || Number(props.product.stock_quantity || 0) <= 0)
const maxQty = computed(() => Math.max(1, Number(props.product?.stock_quantity || 1)))

watch(
  () => props.product,
  (prod) => {
    document.body.style.overflow = prod ? 'hidden' : ''
    if (!prod) return
    activeImageIdx.value = 0
    selectedColor.value = prod.available_colors?.[0] || ''
    selectedSize.value = prod.available_sizes?.[0] || ''
    quantity.value = 1
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (props.product) {
    document.body.style.overflow = ''
  }
})

function handleAdd() {
  if (!props.product || isOutOfStock.value) return
  emit('add-to-cart', {
    product: props.product,
    quantity: quantity.value,
    selectedColor: selectedColor.value,
    selectedSize: selectedSize.value,
  })
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="product"
      class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-sm"
      @click.self="emit('close')"
    >
      <div
        class="relative w-full max-w-3xl max-h-[92dvh] overflow-y-auto rounded-t-3xl sm:rounded-3xl bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 shadow-2xl grid grid-cols-1 md:grid-cols-2 pb-[env(safe-area-inset-bottom)]"
      >
        <button
          type="button"
          class="absolute top-3 right-3 z-10 p-2 rounded-full bg-white/90 dark:bg-stone-800/90 text-stone-700 dark:text-stone-200 hover:bg-stone-100 dark:hover:bg-stone-700 shadow"
          @click="emit('close')"
        >
          <X class="w-5 h-5" />
        </button>

        <!-- Image & Gallery -->
        <div class="flex flex-col bg-stone-100 dark:bg-stone-800">
          <div class="aspect-[3/4] md:aspect-auto md:flex-1 md:min-h-[380px]">
            <ProductImage :src="currentImageUrl" :alt="product.name" />
          </div>
          <div
            v-if="allImages.length > 1"
            class="p-2.5 bg-white/90 dark:bg-stone-900/90 border-t border-stone-200 dark:border-stone-800 flex gap-2 overflow-x-auto scrollbar-thin"
          >
            <button
              v-for="(img, idx) in allImages"
              :key="img.id"
              type="button"
              class="shrink-0 w-14 h-14 rounded-lg overflow-hidden border-2 transition-all"
              :class="idx === activeImageIdx ? 'border-brand-500' : 'border-transparent opacity-70 hover:opacity-100'"
              @click="activeImageIdx = idx"
            >
              <img :src="img.url" :alt="img.caption" class="w-full h-full object-cover" loading="lazy" />
            </button>
          </div>
        </div>

        <!-- Details -->
        <div class="p-6 flex flex-col">
          <div class="flex items-center gap-2 flex-wrap">
            <span
              v-if="product.category_name"
              class="px-2.5 py-0.5 rounded-full text-xs font-medium bg-brand-100 dark:bg-brand-900/40 text-brand-800 dark:text-brand-300"
            >
              {{ product.category_name }}
            </span>
            <span class="text-xs text-stone-400 dark:text-stone-500 uppercase tracking-wider">
              Арт. {{ product.article }}
            </span>
          </div>

          <h2 class="mt-2 font-serif text-2xl font-semibold text-stone-900 dark:text-stone-50 leading-snug">
            {{ product.name }}
          </h2>

          <div class="mt-3 flex items-center gap-3">
            <span class="text-2xl font-bold text-stone-900 dark:text-white">
              {{ formatPrice(product.price) }}
            </span>
            <span
              v-if="isOutOfStock"
              class="px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300"
            >
              Нет в наличии
            </span>
            <span
              v-else
              class="px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300"
            >
              В наличии: {{ product.stock_quantity }} шт.
            </span>
          </div>

          <p
            v-if="product.description"
            class="mt-4 text-sm text-stone-600 dark:text-stone-300 leading-relaxed whitespace-pre-line"
          >
            {{ product.description }}
          </p>

          <!-- Color selection -->
          <div v-if="product.available_colors?.length" class="mt-5">
            <label class="block text-xs font-semibold uppercase tracking-wider text-stone-500 dark:text-stone-400 mb-2">
              Цвет
            </label>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="color in product.available_colors"
                :key="color"
                type="button"
                class="px-3 py-1.5 rounded-xl text-sm border transition-all"
                :class="
                  selectedColor === color
                    ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white font-medium'
                    : 'border-stone-200 dark:border-stone-700 text-stone-700 dark:text-stone-300 hover:border-stone-400'
                "
                @click="selectedColor = color"
              >
                {{ color }}
              </button>
            </div>
          </div>

          <!-- Size selection -->
          <div v-if="product.available_sizes?.length" class="mt-4">
            <label class="block text-xs font-semibold uppercase tracking-wider text-stone-500 dark:text-stone-400 mb-2">
              Размер
            </label>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="size in product.available_sizes"
                :key="size"
                type="button"
                class="min-w-[44px] px-3 py-1.5 rounded-xl text-sm border transition-all"
                :class="
                  selectedSize === size
                    ? 'border-stone-900 dark:border-brand-400 bg-stone-900 dark:bg-brand-600 text-white font-medium'
                    : 'border-stone-200 dark:border-stone-700 text-stone-700 dark:text-stone-300 hover:border-stone-400'
                "
                @click="selectedSize = size"
              >
                {{ size }}
              </button>
            </div>
          </div>

          <!-- Quantity + Add button -->
          <div class="mt-auto pt-6 flex items-center gap-3">
            <div
              v-if="!isOutOfStock"
              class="inline-flex items-center rounded-xl border border-stone-200 dark:border-stone-700 bg-stone-50 dark:bg-stone-800"
            >
              <button
                type="button"
                class="p-2.5 text-stone-600 dark:text-stone-300 hover:text-stone-900 disabled:opacity-40"
                :disabled="quantity <= 1"
                @click="quantity = Math.max(1, quantity - 1)"
              >
                <Minus class="w-4 h-4" />
              </button>
              <span class="w-9 text-center text-sm font-semibold">{{ quantity }}</span>
              <button
                type="button"
                class="p-2.5 text-stone-600 dark:text-stone-300 hover:text-stone-900 disabled:opacity-40"
                :disabled="quantity >= maxQty"
                @click="quantity = Math.min(maxQty, quantity + 1)"
              >
                <Plus class="w-4 h-4" />
              </button>
            </div>

            <button
              type="button"
              :disabled="isOutOfStock"
              class="flex-1 inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold transition-colors"
              :class="
                isOutOfStock
                  ? 'bg-stone-200 dark:bg-stone-800 text-stone-400 cursor-not-allowed'
                  : 'bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white shadow-sm'
              "
              @click="handleAdd"
            >
              <ShoppingBag class="w-4 h-4" />
              <span>{{ isOutOfStock ? 'Нет в наличии' : 'Добавить в корзину' }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
