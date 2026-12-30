import { createRouter, createWebHistory } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

import AdminTelegramSettingsView from '@/views/AdminTelegramSettingsView.vue'
import AuthCallbackView from '@/views/AuthCallbackView.vue'
import CatalogView from '@/views/CatalogView.vue'
import OnboardingView from '@/views/OnboardingView.vue'
import ProfileView from '@/views/ProfileView.vue'
import ReviewsView from '@/views/ReviewsView.vue'
import TelegramLoginView from '@/views/TelegramLoginView.vue'

const routes = [
  {
    path: '/',
    name: 'home',
    component: CatalogView,
    meta: { title: 'Каталог — MEDINA MODA' },
  },
  {
    path: '/catalog',
    name: 'catalog',
    component: CatalogView,
    meta: { title: 'Каталог — MEDINA MODA' },
  },
  {
    path: '/reviews',
    name: 'reviews',
    component: ReviewsView,
    meta: { title: 'Отзывы клиентов — MEDINA MODA' },
  },
  {
    path: '/login',
    name: 'login',
    component: TelegramLoginView,
    meta: { title: 'Вход через Telegram — MEDINA MODA' },
  },
  {
    path: '/auth/callback',
    name: 'auth-callback',
    component: AuthCallbackView,
    meta: { title: 'Подтверждение входа — MEDINA MODA' },
  },
  {
    path: '/onboarding',
    name: 'onboarding',
    component: OnboardingView,
    meta: { requiresAuth: true, title: 'Завершение регистрации — MEDINA MODA' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: ProfileView,
    meta: { requiresAuth: true, requiresOnboarding: true, title: 'Мой профиль — MEDINA MODA' },
  },
  {
    path: '/admin',
    redirect: '/admin/telegram',
  },
  {
    path: '/admin/telegram',
    name: 'admin-telegram',
    component: AdminTelegramSettingsView,
    meta: { title: 'Панель администратора — MEDINA MODA' },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to) {
    if (to.hash) {
      return { el: to.hash, behavior: 'smooth' }
    }
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  if (to.meta?.title) {
    document.title = to.meta.title
  }

  const authStore = useAuthStore()
  if (!authStore.initialized) {
    await authStore.fetchMe()
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    authStore.setReturnTo(to.fullPath)
    return { name: 'login' }
  }

  if (to.meta.requiresOnboarding && authStore.isAuthenticated && !authStore.isOnboarded) {
    authStore.setReturnTo(to.fullPath)
    return { name: 'onboarding' }
  }

  if (to.name === 'onboarding' && authStore.isAuthenticated && authStore.isOnboarded) {
    return { name: 'home' }
  }

  if (to.name === 'login' && authStore.isAuthenticated) {
    return authStore.isOnboarded ? { name: 'home' } : { name: 'onboarding' }
  }

  return true
})

export default router
