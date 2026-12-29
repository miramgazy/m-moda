<script setup>
import { computed } from 'vue'
import { Eye, ShoppingBag } from 'lucide-vue-next'

import ProductImage from '@/components/ProductImage.vue'
import { formatPrice } from '@/utils/format'

const props = defineProps({
  product: { type: Object, required: true },
})

const emit = defineEmits(['open-detail', 'add-to-cart'])

const isOutOfStock = computed(() => Number(props.product.stock_quantity || 0) <= 0)
</script>

<template>
  <article
    class="group flex flex-col rounded-2xl border border-stone-200/80 dark:border-stone-800 bg-white dark:bg-stone-900 overflow-hidden shadow-sm hover:shadow-md transition-all duration-200"
    :class="{ 'opacity-85': isOutOfStock }"
  >
    <!-- Image area -->
    <button
      type="button"
      class="relative aspect-[3/4] w-full overflow-hidden text-left focus:outline-none"
      @click="emit('open-detail', product)"
    >
      <ProductImage
        :src="product.resolved_image_url"
        :alt="product.name"
        img-class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
      />

      <!-- Top badges -->
      <div class="absolute top-2 left-2 right-2 sm:top-3 sm:left-3 sm:right-3 flex items-start justify-between gap-1.5">
        <span
          v-if="product.category_name"
          class="hidden sm:inline-block px-2.5 py-1 rounded-full text-[11px] font-medium bg-white/90 dark:bg-stone-950/85 text-stone-800 dark:text-stone-200 backdrop-blur-sm shadow-sm truncate max-w-[55%]"
        >
          {{ product.category_name }}
        </span>

        <span
          v-if="isOutOfStock"
          class="ml-auto px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full text-[10px] sm:text-[11px] font-semibold bg-red-600 text-white shadow-sm"
        >
          Нет в наличии
        </span>
        <span
          v-else
          class="ml-auto px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full text-[10px] sm:text-[11px] font-medium bg-emerald-600/90 text-white backdrop-blur-sm shadow-sm"
        >
          {{ product.stock_quantity }} шт.
        </span>
      </div>

      <!-- Quick view overlay on hover -->
      <div
        class="absolute inset-x-0 bottom-0 p-3 bg-gradient-to-t from-black/50 via-black/15 to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex justify-end"
      >
        <span
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/95 text-stone-900 text-xs font-medium shadow"
        >
          <Eye class="w-3.5 h-3.5" />
          Подробнее
        </span>
      </div>
    </button>

    <!-- Info body -->
    <div class="p-2.5 sm:p-4 flex flex-col flex-1">
      <div class="text-[10px] sm:text-[11px] uppercase tracking-wider text-stone-400 dark:text-stone-500 font-medium truncate">
        Арт. {{ product.article }}
      </div>

      <button
        type="button"
        class="mt-1 text-left text-xs sm:text-base font-medium text-stone-900 dark:text-stone-100 hover:text-brand-600 dark:hover:text-brand-400 transition-colors line-clamp-2 leading-snug"
        @click="emit('open-detail', product)"
      >
        {{ product.name }}
      </button>

      <!-- Variants preview -->
      <div class="mt-2.5 space-y-1.5 text-xs text-stone-500 dark:text-stone-400">
        <div v-if="product.available_colors?.length" class="flex flex-wrap items-center gap-1">
          <span class="text-stone-400 dark:text-stone-500">Цвета:</span>
          <span
            v-for="color in product.available_colors.slice(0, 3)"
            :key="color"
            class="px-1.5 py-0.5 rounded bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 text-[11px]"
          >
            {{ color }}
          </span>
          <span v-if="product.available_colors.length > 3" class="text-[11px]">
            +{{ product.available_colors.length - 3 }}
          </span>
        </div>

        <div v-if="product.available_sizes?.length" class="flex flex-wrap items-center gap-1">
          <span class="text-stone-400 dark:text-stone-500">Размеры:</span>
          <span
            v-for="size in product.available_sizes.slice(0, 5)"
            :key="size"
            class="px-1.5 py-0.5 rounded border border-stone-200 dark:border-stone-700 text-stone-700 dark:text-stone-300 text-[11px] font-medium"
          >
            {{ size }}
          </span>
        </div>
      </div>

      <!-- Price & CTA (stacked on narrow 2-col mobile, inline on sm+) -->
      <div class="mt-auto pt-3 sm:pt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-3">
        <div class="text-sm sm:text-lg font-bold text-stone-900 dark:text-stone-50">
          {{ formatPrice(product.price) }}
        </div>

        <button
          type="button"
          :disabled="isOutOfStock"
          class="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-3 sm:px-3.5 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            isOutOfStock
              ? 'bg-stone-200 dark:bg-stone-800 text-stone-400 dark:text-stone-500 cursor-not-allowed'
              : 'bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white shadow-sm'
          "
          @click="emit('add-to-cart', product)"
        >
          <ShoppingBag class="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
          <span class="truncate">{{ isOutOfStock ? 'Нет в наличии' : 'В корзину' }}</span>
        </button>
      </div>
    </div>
  </article>
</template>
