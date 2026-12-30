<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Moon, Package, Send, Shield, ShoppingBag, Star, Sun, User } from 'lucide-vue-next'

import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useThemeStore } from '@/stores/theme'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()
const themeStore = useThemeStore()

const isCatalogActive = computed(() => route.path === '/' || route.path === '/catalog')
const isReviewsActive = computed(() => route.path === '/reviews')

function openOrders() {
  if (!authStore.isAuthenticated) {
    authStore.setReturnTo('/profile#orders')
    router.push('/login')
    return
  }
  if (!authStore.isOnboarded) {
    authStore.setReturnTo('/profile#orders')
    router.push('/onboarding')
    return
  }
  router.push('/profile#orders')
}
</script>

<template>
  <header
    class="sticky top-0 z-40 border-b border-stone-200/80 dark:border-stone-800 bg-white/95 dark:bg-stone-950/95 backdrop-blur-md pt-[env(safe-area-inset-top)]"
  >
    <div class="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-14 sm:h-16 flex items-center justify-between gap-2">
      <!-- Brand -->
      <div class="flex items-center gap-4 lg:gap-6 min-w-0">
        <RouterLink to="/" class="flex items-center gap-2 sm:gap-2.5 group shrink-0">
          <div
            class="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-stone-900 dark:bg-brand-500 text-white flex items-center justify-center font-serif font-bold text-base sm:text-lg tracking-tight shadow-sm group-hover:scale-105 transition-transform shrink-0"
          >
            M
          </div>
          <div class="leading-tight">
            <div class="font-serif text-sm sm:text-lg font-semibold tracking-wide text-stone-900 dark:text-stone-50 whitespace-nowrap">
              MEDINA MODA
            </div>
            <div class="text-[9px] sm:text-[10px] uppercase tracking-[0.2em] text-brand-600 dark:text-brand-400 font-medium whitespace-nowrap">
              MMODA Store
            </div>
          </div>
        </RouterLink>

        <nav class="hidden md:flex items-center gap-1">
          <RouterLink
            to="/catalog"
            class="px-3.5 py-2 rounded-lg text-sm font-medium transition-colors"
            :class="
              isCatalogActive
                ? 'bg-stone-100 dark:bg-stone-800 text-stone-900 dark:text-stone-50'
                : 'text-stone-600 dark:text-stone-300 hover:text-stone-900 dark:hover:text-white hover:bg-stone-100/70 dark:hover:bg-stone-800/60'
            "
          >
            Каталог
          </RouterLink>
          <RouterLink
            to="/reviews"
            class="px-3.5 py-2 rounded-lg text-sm font-medium transition-colors flex items-center gap-1.5"
            :class="
              isReviewsActive
                ? 'bg-stone-100 dark:bg-stone-800 text-stone-900 dark:text-stone-50'
                : 'text-stone-600 dark:text-stone-300 hover:text-stone-900 dark:hover:text-white hover:bg-stone-100/70 dark:hover:bg-stone-800/60'
            "
          >
            <Star class="w-4 h-4 text-amber-500" />
            Отзывы
          </RouterLink>
          <button
            v-if="authStore.isAuthenticated"
            type="button"
            class="px-3.5 py-2 rounded-lg text-sm font-medium text-stone-600 dark:text-stone-300 hover:text-stone-900 dark:hover:text-white hover:bg-stone-100/70 dark:hover:bg-stone-800/60 transition-colors flex items-center gap-1.5"
            @click="openOrders"
          >
            <Package class="w-4 h-4" />
            Мои заказы
          </button>
          <RouterLink
            v-if="authStore.canSeeAdminLink"
            to="/admin/telegram"
            class="px-3.5 py-2 rounded-lg text-sm font-medium text-brand-700 dark:text-brand-300 hover:bg-brand-50 dark:hover:bg-brand-950/40 transition-colors flex items-center gap-1.5"
          >
            <Shield class="w-4 h-4" />
            Админ-панель
          </RouterLink>
        </nav>
      </div>

      <!-- Actions (touch-friendly ≥40px targets on mobile) -->
      <div class="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
        <!-- Mobile Reviews shortcut -->
        <RouterLink
          to="/reviews"
          class="md:hidden w-10 h-10 rounded-xl border border-stone-200 dark:border-stone-800 text-amber-500 hover:bg-stone-100 dark:hover:bg-stone-800 transition-colors inline-flex items-center justify-center"
          title="Отзывы клиентов"
        >
          <Star class="w-4 h-4" :class="isReviewsActive ? 'fill-amber-500' : ''" />
        </RouterLink>

        <!-- Theme switch -->
        <button
          type="button"
          class="w-10 h-10 sm:w-auto sm:h-auto sm:p-2 rounded-xl border border-stone-200 dark:border-stone-800 text-stone-600 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800 transition-colors inline-flex items-center justify-center"
          :title="themeStore.isDark ? 'Светлая тема' : 'Тёмная тема'"
          @click="themeStore.toggleTheme()"
        >
          <Sun v-if="themeStore.isDark" class="w-4 h-4" />
          <Moon v-else class="w-4 h-4" />
        </button>

        <!-- Mobile Admin shortcut (when logged in as admin) -->
        <RouterLink
          v-if="authStore.canSeeAdminLink"
          to="/admin/telegram"
          class="md:hidden w-10 h-10 rounded-xl border border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-950/40 text-brand-700 dark:text-brand-300 inline-flex items-center justify-center"
          title="Админ-панель"
        >
          <Shield class="w-4 h-4" />
        </RouterLink>

        <!-- Auth / Profile -->
        <template v-if="authStore.isAuthenticated">
          <button
            type="button"
            class="md:hidden w-10 h-10 rounded-xl border border-stone-200 dark:border-stone-800 text-stone-600 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800 transition-colors inline-flex items-center justify-center"
            title="Мои заказы"
            @click="openOrders"
          >
            <Package class="w-4 h-4" />
          </button>
          <RouterLink
            :to="authStore.isOnboarded ? '/profile' : '/onboarding'"
            class="h-10 inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 rounded-xl border border-stone-200 dark:border-stone-800 bg-stone-50 dark:bg-stone-900 hover:bg-stone-100 dark:hover:bg-stone-800 text-xs sm:text-sm font-medium text-stone-800 dark:text-stone-100 transition-colors max-w-[100px] sm:max-w-[200px]"
            title="Профиль"
          >
            <User class="w-4 h-4 shrink-0 text-brand-600 dark:text-brand-400" />
            <span class="hidden sm:inline truncate">{{ authStore.displayName }}</span>
          </RouterLink>
        </template>
        <template v-else>
          <RouterLink
            to="/login"
            class="h-10 inline-flex items-center gap-1.5 sm:gap-2 px-3 sm:px-3.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs sm:text-sm font-medium shadow-sm transition-colors whitespace-nowrap"
          >
            <Send class="w-4 h-4 shrink-0" />
            <span class="hidden sm:inline">Войти через Telegram</span>
            <span class="sm:hidden">Войти</span>
          </RouterLink>
        </template>

        <!-- Cart button -->
        <button
          type="button"
          class="relative h-10 inline-flex items-center justify-center gap-1.5 sm:gap-2 px-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white text-xs sm:text-sm font-medium shadow-sm transition-colors"
          @click="cartStore.openDrawer()"
        >
          <ShoppingBag class="w-4 h-4 shrink-0" />
          <span class="hidden sm:inline">Корзина</span>
          <span
            v-if="cartStore.totalCount > 0"
            class="min-w-[20px] h-5 px-1.5 rounded-full bg-brand-400 dark:bg-stone-950 text-stone-950 dark:text-brand-300 text-xs font-bold flex items-center justify-center"
          >
            {{ cartStore.totalCount }}
          </span>
        </button>
      </div>
    </div>
  </header>
</template>
