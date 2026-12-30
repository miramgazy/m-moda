<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Filter, RotateCcw, Search, SlidersHorizontal, Sparkles } from 'lucide-vue-next'

import ProductCard from '@/components/ProductCard.vue'
import ProductDetailModal from '@/components/ProductDetailModal.vue'
import SingleProductShowcase from '@/components/SingleProductShowcase.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'

const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()
const catalogStore = useCatalogStore()

const selectedProduct = ref(null)
let searchTimer = null

const hasActiveFilters = computed(() =>
  Boolean(
    catalogStore.filters.search.trim()
      || catalogStore.filters.category
      || catalogStore.filters.color
      || catalogStore.filters.size
      || catalogStore.filters.inStockOnly,
  ),
)

const isSingleProductMode = computed(
  () =>
    !catalogStore.loading
    && !hasActiveFilters.value
    && catalogStore.allProducts.length === 1
    && catalogStore.products.length === 1,
)

const hasColorsFilter = computed(() => catalogStore.availableColors.length > 0)
const hasSizesFilter = computed(() => catalogStore.availableSizes.length > 0)

onMounted(async () => {
  await catalogStore.loadInitialCatalog()
  cartStore.syncStockFromCatalog(catalogStore.allProducts)
})

watch(
  () => catalogStore.filters.search,
  () => {
    if (searchTimer) clearTimeout(searchTimer)
    searchTimer = setTimeout(() => {
      catalogStore.fetchProducts()
    }, 300)
  },
)

watch(
  () => [
    catalogStore.filters.category,
    catalogStore.filters.color,
    catalogStore.filters.size,
    catalogStore.filters.inStockOnly,
  ],
  () => {
    catalogStore.fetchProducts()
  },
)

function handleAddToCart({
  product,
  quantity = 1,
  selectedColor = '',
  selectedSize = '',
  openCartAfter = false,
}) {
  if (Number(product.stock_quantity || 0) <= 0) return

  const payload = {
    product,
    quantity,
    selectedColor: selectedColor || product.available_colors?.[0] || '',
    selectedSize: selectedSize || product.available_sizes?.[0] || '',
  }

  if (!authStore.isAuthenticated) {
    authStore.setPendingCartItem(payload)
    authStore.setReturnTo('/')
    selectedProduct.value = null
    router.push('/login')
    return
  }

  if (!authStore.isOnboarded) {
    authStore.setPendingCartItem(payload)
    authStore.setReturnTo('/')
    selectedProduct.value = null
    router.push('/onboarding')
    return
  }

  const added = cartStore.addItem(payload.product, {
    quantity: payload.quantity,
    selectedColor: payload.selectedColor,
    selectedSize: payload.selectedSize,
  })
  if (added) {
    selectedProduct.value = null
    if (openCartAfter) {
      cartStore.openDrawer()
    }
  }
}

function handleQuickAdd(product) {
  if (
    (product.available_colors?.length || 0) > 1 ||
    (product.available_sizes?.length || 0) > 1
  ) {
    selectedProduct.value = product
    return
  }
  handleAddToCart({ product, quantity: 1 })
}
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">
    <!-- Error banner -->
    <div
      v-if="catalogStore.error"
      class="p-4 rounded-2xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300"
    >
      {{ catalogStore.error }}
    </div>

    <!-- MODE A: Single-Product Flagship Showcase (when 1 active product exists) -->
    <SingleProductShowcase
      v-if="isSingleProductMode"
      :product="catalogStore.products[0]"
      @add-to-cart="handleAddToCart"
    />

    <!-- MODE B: Multi-Product Universal Catalog (activates automatically when 2+ products exist) -->
    <template v-else>
      <!-- Neutral universal hero banner -->
      <section
        class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-stone-900 via-stone-800 to-brand-900 text-white p-6 sm:p-10 shadow-lg"
      >
        <div class="relative z-10 max-w-2xl">
          <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 backdrop-blur-sm text-brand-200 text-xs font-medium mb-4">
            <Sparkles class="w-3.5 h-3.5" />
            Интернет-магазин MEDINA MODA
          </div>
          <h1 class="font-serif text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">
            Товары для красоты, здоровья и стиля
          </h1>
          <p class="mt-3 text-sm sm:text-base text-stone-300 leading-relaxed">
            Актуальное наличие на складе, быстрая доставка по Казахстану и самовывоз ({{ catalogStore.pickupAddress.city }}).
          </p>
        </div>
        <div
          class="pointer-events-none absolute -right-12 -bottom-16 w-64 h-64 rounded-full bg-brand-500/20 blur-3xl"
        />
      </section>

      <!-- Category Pills (shown when 2+ categories exist) -->
      <div v-if="catalogStore.categories.length > 1" class="flex items-center gap-2 overflow-x-auto pb-1 no-scrollbar -mx-1 px-1">
        <button
          type="button"
          class="shrink-0 px-4 py-2 rounded-full text-sm font-medium transition-colors"
          :class="
            !catalogStore.filters.category
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800'
          "
          @click="catalogStore.filters.category = ''"
        >
          Все категории
        </button>
        <button
          v-for="cat in catalogStore.categories"
          :key="cat.id"
          type="button"
          class="shrink-0 px-4 py-2 rounded-full text-sm font-medium transition-colors"
          :class="
            catalogStore.filters.category === cat.slug
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-white dark:bg-stone-900 border border-stone-200 dark:border-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800'
          "
          @click="catalogStore.filters.category = cat.slug"
        >
          {{ cat.name }}
          <span class="ml-1 text-xs opacity-70">{{ cat.products_count }}</span>
        </button>
      </div>

      <!-- Smart Search & Filter Bar (color/size appear ONLY when products have them) -->
      <section
        v-if="catalogStore.allProducts.length > 1 || hasActiveFilters"
        class="p-4 rounded-2xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-sm space-y-3"
      >
        <div class="flex flex-wrap gap-3 items-center">
          <!-- Search -->
          <div class="flex-1 min-w-[220px] relative">
            <Search class="w-4 h-4 text-stone-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              v-model="catalogStore.filters.search"
              type="search"
              placeholder="Поиск по названию или артикулу..."
              class="w-full pl-10 pr-4 py-2.5 rounded-xl border border-stone-200 dark:border-stone-700 bg-stone-50 dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            />
          </div>

          <!-- Color (only if catalog has colors) -->
          <div v-if="hasColorsFilter" class="w-full sm:w-44">
            <select
              v-model="catalogStore.filters.color"
              class="w-full px-3 py-2.5 rounded-xl border border-stone-200 dark:border-stone-700 bg-stone-50 dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            >
              <option value="">Все цвета</option>
              <option v-for="color in catalogStore.availableColors" :key="color" :value="color">
                {{ color }}
              </option>
            </select>
          </div>

          <!-- Size (only if catalog has sizes) -->
          <div v-if="hasSizesFilter" class="w-full sm:w-44">
            <select
              v-model="catalogStore.filters.size"
              class="w-full px-3 py-2.5 rounded-xl border border-stone-200 dark:border-stone-700 bg-stone-50 dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
            >
              <option value="">Все размеры</option>
              <option v-for="size in catalogStore.availableSizes" :key="size" :value="size">
                {{ size }}
              </option>
            </select>
          </div>

          <!-- In Stock Toggle + Reset -->
          <div class="flex items-center gap-3 ml-auto">
            <label class="inline-flex items-center gap-2 text-sm text-stone-700 dark:text-stone-300 cursor-pointer select-none whitespace-nowrap">
              <input
                v-model="catalogStore.filters.inStockOnly"
                type="checkbox"
                class="w-4 h-4 rounded border-stone-300 text-brand-600 focus:ring-brand-500"
              />
              <span>Только в наличии</span>
            </label>

            <button
              type="button"
              class="p-2 rounded-xl border border-stone-200 dark:border-stone-700 text-stone-500 hover:text-stone-900 dark:hover:text-white hover:bg-stone-100 dark:hover:bg-stone-800 transition-colors"
              title="Сбросить фильтры"
              @click="catalogStore.resetFilters()"
            >
              <RotateCcw class="w-4 h-4" />
            </button>
          </div>
        </div>
      </section>

      <!-- Loading skeleton -->
      <div
        v-if="catalogStore.loading && !catalogStore.products.length"
        class="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-5"
      >
        <div
          v-for="n in 4"
          :key="n"
          class="rounded-2xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 overflow-hidden animate-pulse"
        >
          <div class="aspect-[3/4] bg-stone-200 dark:bg-stone-800" />
          <div class="p-4 space-y-3">
            <div class="h-3 w-20 bg-stone-200 dark:bg-stone-800 rounded" />
            <div class="h-4 w-3/4 bg-stone-200 dark:bg-stone-800 rounded" />
            <div class="h-6 w-28 bg-stone-200 dark:bg-stone-800 rounded" />
          </div>
        </div>
      </div>

      <!-- Empty state -->
      <div
        v-else-if="!catalogStore.products.length"
        class="py-16 text-center rounded-3xl border border-dashed border-stone-300 dark:border-stone-700 bg-white/60 dark:bg-stone-900/50"
      >
        <SlidersHorizontal class="w-10 h-10 mx-auto text-stone-400 mb-3" />
        <h3 class="text-lg font-semibold text-stone-800 dark:text-stone-100">Товары не найдены</h3>
        <p class="mt-1 text-sm text-stone-500 dark:text-stone-400">
          Попробуйте изменить поисковый запрос или сбросить фильтры
        </p>
        <button
          v-if="hasActiveFilters"
          type="button"
          class="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-stone-900 dark:bg-brand-600 text-white text-sm font-medium"
          @click="catalogStore.resetFilters()"
        >
          <Filter class="w-4 h-4" />
          Показать весь каталог
        </button>
      </div>

      <!-- Product Grid (2 columns on mobile like Kaspi/Lamoda, 3-4 on desktop) -->
      <section
        v-else
        class="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-5"
      >
        <ProductCard
          v-for="product in catalogStore.products"
          :key="product.id"
          :product="product"
          @open-detail="selectedProduct = $event"
          @add-to-cart="handleQuickAdd"
        />
      </section>
    </template>

    <ProductDetailModal
      :product="selectedProduct"
      @close="selectedProduct = null"
      @add-to-cart="handleAddToCart"
    />
  </div>
</template>
