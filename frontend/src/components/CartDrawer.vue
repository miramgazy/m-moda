<script setup>
import { useRouter } from 'vue-router'
import { Minus, Plus, ShoppingBag, Trash2, X } from 'lucide-vue-next'

import ProductImage from '@/components/ProductImage.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { formatPrice } from '@/utils/format'

const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

function proceedToCheckout() {
  if (!authStore.isAuthenticated) {
    cartStore.closeDrawer()
    authStore.setReturnTo('/')
    router.push('/login')
    return
  }
  if (!authStore.isOnboarded) {
    cartStore.closeDrawer()
    authStore.setReturnTo('/')
    router.push('/onboarding')
    return
  }
  cartStore.openCheckout()
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="cartStore.isDrawerOpen"
      class="fixed inset-0 z-50 flex justify-end bg-black/55 backdrop-blur-sm"
      @click.self="cartStore.closeDrawer()"
    >
      <aside
        class="w-full max-w-md h-[100dvh] bg-white dark:bg-stone-900 border-l border-stone-200 dark:border-stone-800 shadow-2xl flex flex-col"
      >
        <!-- Header -->
        <div class="px-5 py-4 border-b border-stone-200 dark:border-stone-800 flex items-center justify-between">
          <div class="flex items-center gap-2.5">
            <ShoppingBag class="w-5 h-5 text-brand-600 dark:text-brand-400" />
            <h2 class="font-serif text-lg font-semibold">Корзина</h2>
            <span
              v-if="cartStore.totalCount"
              class="px-2 py-0.5 rounded-full text-xs font-semibold bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300"
            >
              {{ cartStore.totalCount }} шт.
            </span>
          </div>
          <button
            type="button"
            class="p-2 rounded-lg text-stone-500 hover:bg-stone-100 dark:hover:bg-stone-800"
            @click="cartStore.closeDrawer()"
          >
            <X class="w-5 h-5" />
          </button>
        </div>

        <!-- Items -->
        <div class="flex-1 overflow-y-auto p-5 space-y-4 scrollbar-thin">
          <div
            v-if="!cartStore.items.length"
            class="h-full flex flex-col items-center justify-center text-center py-16 text-stone-500 dark:text-stone-400"
          >
            <div class="w-16 h-16 rounded-full bg-stone-100 dark:bg-stone-800 flex items-center justify-center mb-4">
              <ShoppingBag class="w-8 h-8 text-stone-400" />
            </div>
            <p class="font-medium text-stone-700 dark:text-stone-200">Корзина пока пуста</p>
            <p class="mt-1 text-sm">Добавьте понравившиеся модели из каталога MEDINA MODA</p>
          </div>

          <div
            v-for="item in cartStore.items"
            :key="item.key"
            class="flex gap-3.5 p-3 rounded-2xl border border-stone-200/80 dark:border-stone-800 bg-stone-50/70 dark:bg-stone-950/60"
          >
            <div class="w-20 h-24 rounded-xl overflow-hidden shrink-0">
              <ProductImage :src="item.image" :alt="item.name" />
            </div>

            <div class="flex-1 min-w-0 flex flex-col">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <div class="text-sm font-medium text-stone-900 dark:text-stone-100 truncate">
                    {{ item.name }}
                  </div>
                  <div class="text-[11px] text-stone-400">Арт. {{ item.article }}</div>
                </div>
                <button
                  type="button"
                  class="p-1 text-stone-400 hover:text-red-500 transition-colors"
                  title="Удалить"
                  @click="cartStore.removeItem(item.key)"
                >
                  <Trash2 class="w-4 h-4" />
                </button>
              </div>

              <div class="mt-1 flex flex-wrap gap-1.5 text-[11px] text-stone-500 dark:text-stone-400">
                <span v-if="item.selected_color" class="px-1.5 py-0.5 rounded bg-white dark:bg-stone-800 border border-stone-200 dark:border-stone-700">
                  {{ item.selected_color }}
                </span>
                <span v-if="item.selected_size" class="px-1.5 py-0.5 rounded bg-white dark:bg-stone-800 border border-stone-200 dark:border-stone-700">
                  Размер: {{ item.selected_size }}
                </span>
              </div>

              <div class="mt-auto pt-2 flex items-center justify-between gap-2">
                <div class="inline-flex items-center rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900">
                  <button
                    type="button"
                    class="p-1.5 text-stone-600 dark:text-stone-300 hover:text-stone-900"
                    @click="cartStore.updateQuantity(item.key, item.quantity - 1)"
                  >
                    <Minus class="w-3.5 h-3.5" />
                  </button>
                  <span class="w-7 text-center text-xs font-semibold">{{ item.quantity }}</span>
                  <button
                    type="button"
                    class="p-1.5 text-stone-600 dark:text-stone-300 hover:text-stone-900 disabled:opacity-35"
                    :disabled="item.quantity >= item.stock_quantity"
                    @click="cartStore.updateQuantity(item.key, item.quantity + 1)"
                  >
                    <Plus class="w-3.5 h-3.5" />
                  </button>
                </div>

                <div class="text-sm font-bold text-stone-900 dark:text-stone-50">
                  {{ formatPrice(item.price * item.quantity) }}
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Footer -->
        <div
          v-if="cartStore.items.length"
          class="px-5 pt-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] border-t border-stone-200 dark:border-stone-800 bg-stone-50/80 dark:bg-stone-950/60 space-y-3"
        >
          <div class="flex items-center justify-between text-sm">
            <span class="text-stone-500 dark:text-stone-400">Товары ({{ cartStore.totalCount }} шт.)</span>
            <span class="text-lg font-bold text-stone-900 dark:text-stone-50">
              {{ formatPrice(cartStore.subtotal) }}
            </span>
          </div>

          <button
            type="button"
            class="w-full py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm shadow-sm transition-colors"
            @click="proceedToCheckout"
          >
            {{ authStore.isAuthenticated ? 'Оформить заказ' : 'Войти через Telegram и оформить' }}
          </button>
        </div>
      </aside>
    </div>
  </Teleport>
</template>
