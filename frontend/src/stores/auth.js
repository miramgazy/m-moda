import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api, STORAGE_KEYS } from '@/api/client'

const PENDING_CART_KEY = 'mmoda_pending_cart_item'
const RETURN_TO_KEY = 'mmoda_return_to'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const accessToken = ref(localStorage.getItem(STORAGE_KEYS.CUSTOMER_ACCESS) || '')
  const refreshToken = ref(localStorage.getItem(STORAGE_KEYS.CUSTOMER_REFRESH) || '')
  const hasAdminSession = ref(Boolean(localStorage.getItem(STORAGE_KEYS.ADMIN_ACCESS)))
  const initialized = ref(false)
  const loading = ref(false)

  const pendingCartItem = ref(loadPendingCartItem())
  const returnTo = ref(localStorage.getItem(RETURN_TO_KEY) || sessionStorage.getItem(RETURN_TO_KEY) || '')

  const isAuthenticated = computed(() => Boolean(accessToken.value && user.value))
  const isOnboarded = computed(() => Boolean(user.value?.onboarding_completed))
  const isAdmin = computed(() => Boolean(user.value?.is_admin))
  const canSeeAdminLink = computed(() => isAdmin.value || hasAdminSession.value)
  const displayName = computed(() => {
    if (!user.value) return ''
    const full = `${user.value.first_name || ''} ${user.value.last_name || ''}`.trim()
    return full || user.value.phone || 'Профиль'
  })

  function loadPendingCartItem() {
    try {
      const raw = localStorage.getItem(PENDING_CART_KEY) || sessionStorage.getItem(PENDING_CART_KEY)
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  }

  function setTokens(access, refresh) {
    accessToken.value = access || ''
    refreshToken.value = refresh || ''
    if (access) {
      localStorage.setItem(STORAGE_KEYS.CUSTOMER_ACCESS, access)
    } else {
      localStorage.removeItem(STORAGE_KEYS.CUSTOMER_ACCESS)
    }
    if (refresh) {
      localStorage.setItem(STORAGE_KEYS.CUSTOMER_REFRESH, refresh)
    } else {
      localStorage.removeItem(STORAGE_KEYS.CUSTOMER_REFRESH)
    }
  }

  function setPendingCartItem(item) {
    pendingCartItem.value = item
    if (item) {
      localStorage.setItem(PENDING_CART_KEY, JSON.stringify(item))
    } else {
      localStorage.removeItem(PENDING_CART_KEY)
      sessionStorage.removeItem(PENDING_CART_KEY)
    }
  }

  function setReturnTo(path) {
    returnTo.value = path || ''
    if (path) {
      localStorage.setItem(RETURN_TO_KEY, path)
    } else {
      localStorage.removeItem(RETURN_TO_KEY)
      sessionStorage.removeItem(RETURN_TO_KEY)
    }
  }

  function consumePendingCartItem() {
    const item = pendingCartItem.value
    setPendingCartItem(null)
    return item
  }

  function consumeReturnTo() {
    const target = returnTo.value
    setReturnTo('')
    return target
  }

  async function initTelegramAuth() {
    return await api.post('/auth/telegram/init/')
  }

  function setAdminSession(active) {
    hasAdminSession.value = Boolean(active)
  }

  function applyAdminTokensIfPresent(data) {
    if (data?.admin_access) {
      localStorage.setItem(STORAGE_KEYS.ADMIN_ACCESS, data.admin_access)
      if (data.admin_refresh) {
        localStorage.setItem(STORAGE_KEYS.ADMIN_REFRESH, data.admin_refresh)
      }
      hasAdminSession.value = true
    }
  }

  async function pollStatus(token) {
    const data = await api.get(`/auth/telegram/status/?token=${encodeURIComponent(token)}`)
    if (data.status === 'verified' && data.access) {
      setTokens(data.access, data.refresh)
      applyAdminTokensIfPresent(data)
      user.value = data.profile
      initialized.value = true
    }
    return data
  }

  async function exchangeToken(token) {
    const data = await api.post('/auth/telegram/exchange/', { token })
    if (data.status === 'verified' && data.access) {
      setTokens(data.access, data.refresh)
      applyAdminTokensIfPresent(data)
      user.value = data.profile
      initialized.value = true
    }
    return data
  }

  async function fetchMe() {
    if (!localStorage.getItem(STORAGE_KEYS.CUSTOMER_ACCESS)) {
      user.value = null
      initialized.value = true
      return null
    }
    loading.value = true
    try {
      const profile = await api.get('/auth/me/')
      user.value = profile
      accessToken.value = localStorage.getItem(STORAGE_KEYS.CUSTOMER_ACCESS) || ''
      refreshToken.value = localStorage.getItem(STORAGE_KEYS.CUSTOMER_REFRESH) || ''
      return profile
    } catch {
      logout()
      return null
    } finally {
      loading.value = false
      initialized.value = true
    }
  }

  async function completeOnboarding(payload) {
    const updated = await api.put('/profile/', payload)
    user.value = updated
    return updated
  }

  async function updateProfile(payload) {
    return await completeOnboarding(payload)
  }

  function logout() {
    setTokens('', '')
    localStorage.removeItem(STORAGE_KEYS.ADMIN_ACCESS)
    localStorage.removeItem(STORAGE_KEYS.ADMIN_REFRESH)
    hasAdminSession.value = false
    user.value = null
    setPendingCartItem(null)
    setReturnTo('')
    api.post('/admin/auth/logout/').catch(() => {})
  }

  return {
    user,
    accessToken,
    refreshToken,
    hasAdminSession,
    initialized,
    loading,
    pendingCartItem,
    returnTo,
    isAuthenticated,
    isOnboarded,
    isAdmin,
    canSeeAdminLink,
    setAdminSession,
    displayName,
    setPendingCartItem,
    setReturnTo,
    consumePendingCartItem,
    consumeReturnTo,
    initTelegramAuth,
    pollStatus,
    exchangeToken,
    fetchMe,
    completeOnboarding,
    updateProfile,
    logout,
  }
})
