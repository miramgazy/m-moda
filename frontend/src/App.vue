<script setup>
import { onMounted, watch } from 'vue'
import { CheckCircle2 } from 'lucide-vue-next'

import CartDrawer from '@/components/CartDrawer.vue'
import CheckoutModal from '@/components/CheckoutModal.vue'
import HeaderBar from '@/components/HeaderBar.vue'
import SocialLinks from '@/components/SocialLinks.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'
import { useThemeStore } from '@/stores/theme'

const authStore = useAuthStore()
const cartStore = useCartStore()
const catalogStore = useCatalogStore()
const themeStore = useThemeStore()

onMounted(() => {
  themeStore.initTheme()
  catalogStore.fetchStoreSettings()
})

// Lock background page scroll when CartDrawer or CheckoutModal is open (important for iOS Safari)
watch(
  () => cartStore.isDrawerOpen || cartStore.isCheckoutOpen,
  (locked) => {
    document.body.style.overflow = locked ? 'hidden' : ''
  },
)
</script>

<template>
  <div class="min-h-[100dvh] flex flex-col bg-stone-50 dark:bg-stone-950 text-stone-900 dark:text-stone-100">
    <HeaderBar />

    <main class="flex-1">
      <RouterView />
    </main>

    <footer
      class="border-t border-stone-200/80 dark:border-stone-800 bg-white dark:bg-stone-950 mt-10 pb-[calc(5.5rem+env(safe-area-inset-bottom))] lg:pb-6"
    >
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-stone-500 dark:text-stone-400 text-center sm:text-left">
        <div class="flex flex-col sm:flex-row items-center gap-1 sm:gap-2">
          <span class="font-serif font-semibold text-stone-800 dark:text-stone-200">MEDINA MODA (MMODA)</span>
          <span class="hidden sm:inline">•</span>
          <span>{{ catalogStore.formattedPickupAddress }}</span>
        </div>
        <div class="flex flex-col sm:flex-row items-center gap-3 sm:gap-4">
          <SocialLinks variant="compact" />
          <div class="flex items-center gap-4">
            <RouterLink to="/catalog" class="py-1 hover:text-stone-900 dark:hover:text-stone-200 transition-colors">
              Каталог
            </RouterLink>
            <RouterLink to="/reviews" class="py-1 hover:text-stone-900 dark:hover:text-stone-200 transition-colors">
              Отзывы
            </RouterLink>
            <RouterLink
              v-if="authStore.canSeeAdminLink"
              to="/admin/telegram"
              class="py-1 hover:text-stone-900 dark:hover:text-stone-200 transition-colors"
            >
              Панель администратора
            </RouterLink>
          </div>
        </div>
      </div>
    </footer>

    <CartDrawer />
    <CheckoutModal />

    <!-- Toast notification (positioned cleanly above mobile bottom bar) -->
    <Transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="translate-y-4 opacity-0"
      enter-to-class="translate-y-0 opacity-100"
      leave-active-class="transition duration-150 ease-in"
      leave-from-class="translate-y-0 opacity-100"
      leave-to-class="translate-y-4 opacity-0"
    >
      <div
        v-if="cartStore.toastMessage"
        class="fixed bottom-24 sm:bottom-5 left-4 right-4 sm:left-auto sm:right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-2xl bg-stone-900 dark:bg-stone-100 text-white dark:text-stone-900 text-sm font-medium shadow-xl"
      >
        <CheckCircle2 class="w-4 h-4 text-emerald-400 dark:text-emerald-600 shrink-0" />
        <span class="line-clamp-2">{{ cartStore.toastMessage }}</span>
      </div>
    </Transition>
  </div>
</template>
