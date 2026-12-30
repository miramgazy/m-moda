<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Copy,
  Eye,
  EyeOff,
  ExternalLink,
  KeyRound,
  Loader2,
  LogOut,
  MapPin,
  MessageSquareText,
  Package,
  Printer,
  RefreshCw,
  Save,
  Send,
  Share2,
  Shield,
  Sparkles,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-vue-next'

import { adminApi, STORAGE_KEYS } from '@/api/client'
import AdminOrdersTab from '@/components/AdminOrdersTab.vue'
import AdminReviewsTab from '@/components/AdminReviewsTab.vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { extractApiError, formatDateTime } from '@/utils/format'

const authStore = useAuthStore()
const catalogStore = useCatalogStore()
const isLoggedIn = ref(Boolean(localStorage.getItem(STORAGE_KEYS.ADMIN_ACCESS)))
const activeTab = ref('orders') // orders | telegram | socials | users | printers
const currentAdmin = ref(null)

// Admin Login (password + Telegram)
const loginForm = reactive({
  username: '',
  password: '',
})
const loginLoading = ref(false)
const loginError = ref('')

const tgLoginState = ref('idle') // idle | waiting
const tgLoginLoading = ref(false)
const tgDeepLink = ref('')
const tgBotUsername = ref('')
const tgSessionToken = ref('')
let tgPollTimer = null

// Telegram Bot Settings
const settingsLoading = ref(false)
const saving = ref(false)
const testing = ref(false)
const showBotToken = ref(false)
const feedback = ref({ type: '', message: '' })
const testResult = ref(null)

const botMeta = reactive({
  has_token: false,
  masked_token: '',
  is_configured: false,
  webhook_url: '',
  updated_at: '',
})

const form = reactive({
  bot_token: '',
  bot_username: '',
  manager_chat_ids: '',
  public_base_url: 'https://catalog.medinamoda.kz',
  bot_mode: 'polling',
  is_active: true,
})

// Admin Users Management (superuser + sales managers)
const canManageAdmins = ref(false)
const canCreateSuperusers = ref(false)
const isSuperuser = computed(() => Boolean(currentAdmin.value?.is_superuser))
const adminUsers = ref([])
const usersLoading = ref(false)
const userFeedback = ref({ type: '', message: '' })
const creatingUser = ref(false)
const createdCredentials = ref(null)

const newUserForm = reactive({
  username: '',
  email: '',
  first_name: '',
  last_name: '',
  password: '',
  telegram_user_id: '',
  is_superuser: false,
})

// Print Agents
const printAgents = ref([])
const agentsLoading = ref(false)
let agentsTimer = null

// Reviews moderation pending badge count
const pendingReviewsCount = ref(0)

// Store Pickup Address & Social Links Settings
const socialsForm = reactive({
  pickup_city: '',
  pickup_postal_code: '',
  pickup_address: '',
  instagram_url: '',
  tiktok_url: '',
  whatsapp_phone: '',
  whatsapp_url: '',
})
const socialsSaving = ref(false)
const socialsFeedback = ref({ type: '', message: '' })

function generateStrongPassword() {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
  const pick = (n) => {
    const arr = new Uint32Array(n)
    crypto.getRandomValues(arr)
    return Array.from(arr, (v) => chars[v % chars.length]).join('')
  }
  newUserForm.password = `${pick(4)}-${pick(4)}-${pick(4)}-${pick(4)}`
}

async function copyText(value) {
  try {
    await navigator.clipboard.writeText(value)
    userFeedback.value = { type: 'success', message: 'Скопировано в буфер обмена.' }
  } catch {
    // Ignore clipboard failure
  }
}

function applyServerSettings(data) {
  botMeta.has_token = Boolean(data.has_token)
  botMeta.masked_token = data.masked_token || ''
  botMeta.is_configured = Boolean(data.is_configured)
  botMeta.webhook_url = data.webhook_url || ''
  botMeta.updated_at = data.updated_at || ''

  form.bot_token = ''
  form.bot_username = data.bot_username || ''
  form.manager_chat_ids = data.manager_chat_ids || ''
  form.public_base_url = data.public_base_url || ''
  form.bot_mode = data.bot_mode || 'polling'
  form.is_active = Boolean(data.is_active)
}

async function fetchSettings() {
  settingsLoading.value = true
  feedback.value = { type: '', message: '' }
  try {
    const data = await adminApi.get('/admin/telegram/settings/')
    applyServerSettings(data)
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
    } else {
      feedback.value = {
        type: 'error',
        message: extractApiError(err, 'Не удалось загрузить настройки бота.'),
      }
    }
  } finally {
    settingsLoading.value = false
  }
}

async function fetchAdminUsers() {
  if (!isLoggedIn.value) return
  usersLoading.value = true
  try {
    const data = await adminApi.get('/admin/users/')
    currentAdmin.value = data.me || null
    canManageAdmins.value = Boolean(data.can_manage_admins)
    canCreateSuperusers.value = Boolean(data.can_create_superusers)
    adminUsers.value = Array.isArray(data.users) ? data.users : []
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
    }
  } finally {
    usersLoading.value = false
  }
}

async function fetchPrintAgents() {
  if (!isLoggedIn.value) return
  agentsLoading.value = true
  try {
    const data = await adminApi.get('/admin/print-agents/')
    printAgents.value = Array.isArray(data) ? data : []
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
    }
  } finally {
    agentsLoading.value = false
  }
}

function startAgentsPolling() {
  if (agentsTimer) clearInterval(agentsTimer)
  agentsTimer = setInterval(fetchPrintAgents, 15000)
}

function stopAgentsPolling() {
  if (agentsTimer) {
    clearInterval(agentsTimer)
    agentsTimer = null
  }
}

async function fetchStoreSocials() {
  if (!isLoggedIn.value) return
  try {
    const data = await adminApi.get('/admin/store/settings/')
    socialsForm.pickup_city = data.pickup_city || ''
    socialsForm.pickup_postal_code = data.pickup_postal_code || ''
    socialsForm.pickup_address = data.pickup_address || ''
    socialsForm.instagram_url = data.instagram_url || ''
    socialsForm.tiktok_url = data.tiktok_url || ''
    socialsForm.whatsapp_phone = data.whatsapp_phone || ''
    socialsForm.whatsapp_url = data.whatsapp_url || ''
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
    }
  }
}

async function saveStoreSocials() {
  socialsSaving.value = true
  socialsFeedback.value = { type: '', message: '' }
  try {
    const data = await adminApi.put('/admin/store/settings/', {
      pickup_city: socialsForm.pickup_city.trim(),
      pickup_postal_code: socialsForm.pickup_postal_code.trim(),
      pickup_address: socialsForm.pickup_address.trim(),
      instagram_url: socialsForm.instagram_url.trim(),
      tiktok_url: socialsForm.tiktok_url.trim(),
      whatsapp_phone: socialsForm.whatsapp_phone.trim(),
    })
    socialsForm.pickup_city = data.pickup_city || ''
    socialsForm.pickup_postal_code = data.pickup_postal_code || ''
    socialsForm.pickup_address = data.pickup_address || ''
    socialsForm.instagram_url = data.instagram_url || ''
    socialsForm.tiktok_url = data.tiktok_url || ''
    socialsForm.whatsapp_phone = data.whatsapp_phone || ''
    socialsForm.whatsapp_url = data.whatsapp_url || ''
    catalogStore.storeSettings = {
      instagram_url: data.instagram_url || '',
      tiktok_url: data.tiktok_url || '',
      whatsapp_phone: data.whatsapp_phone || '',
      whatsapp_url: data.whatsapp_url || '',
    }
    catalogStore.pickupAddress = {
      city: data.pickup_city || catalogStore.pickupAddress.city,
      postal_code: data.pickup_postal_code ?? '',
      address: data.pickup_address || catalogStore.pickupAddress.address,
    }
    socialsFeedback.value = {
      type: 'success',
      message: 'Адрес самовывоза и соцсети сохранены и сразу обновлены на сайте.',
    }
  } catch (err) {
    socialsFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось сохранить настройки магазина.'),
    }
  } finally {
    socialsSaving.value = false
  }
}

async function fetchPendingReviewsCount() {
  if (!isLoggedIn.value) return
  try {
    const data = await adminApi.get('/admin/reviews/?status=pending')
    if (data?.counts) {
      pendingReviewsCount.value = Number(data.counts.pending || 0)
    }
  } catch {
    // Ignore badge fetch errors
  }
}

async function loadAllAdminData() {
  await fetchAdminUsers()
  if (!isLoggedIn.value) return

  fetchPendingReviewsCount()
  if (currentAdmin.value?.is_superuser) {
    await Promise.all([fetchSettings(), fetchStoreSocials(), fetchPrintAgents()])
    startAgentsPolling()
  } else {
    activeTab.value = 'orders'
    stopAgentsPolling()
  }
}

async function handleAdminLogin() {
  loginLoading.value = true
  loginError.value = ''
  try {
    const data = await adminApi.post('/admin/auth/login/', {
      username: loginForm.username.trim(),
      password: loginForm.password,
    })
    localStorage.setItem(STORAGE_KEYS.ADMIN_ACCESS, data.access)
    localStorage.setItem(STORAGE_KEYS.ADMIN_REFRESH, data.refresh)
    authStore.setAdminSession(true)
    currentAdmin.value = data.user || null
    isLoggedIn.value = true
    loginForm.password = ''
    await loadAllAdminData()
  } catch (err) {
    loginError.value = extractApiError(err, 'Неверный логин или пароль администратора.')
  } finally {
    loginLoading.value = false
  }
}

function stopTgLoginPolling() {
  if (tgPollTimer) {
    clearInterval(tgPollTimer)
    tgPollTimer = null
  }
}

async function startAdminTelegramLogin() {
  tgLoginLoading.value = true
  loginError.value = ''
  stopTgLoginPolling()
  try {
    const data = await adminApi.post('/auth/telegram/init/')
    tgSessionToken.value = data.session_token
    tgDeepLink.value = data.deep_link
    tgBotUsername.value = data.bot_username
    tgLoginState.value = 'waiting'
    const popup = window.open(data.deep_link, '_blank', 'noopener,noreferrer')
    if (!popup) {
      window.location.href = data.deep_link
    }

    tgPollTimer = setInterval(async () => {
      if (!tgSessionToken.value) return
      try {
        const res = await adminApi.get(
          `/admin/auth/telegram/status/?token=${encodeURIComponent(tgSessionToken.value)}`,
        )
        if (res.status === 'verified' && res.access) {
          stopTgLoginPolling()
          tgLoginState.value = 'idle'
          localStorage.setItem(STORAGE_KEYS.ADMIN_ACCESS, res.access)
          localStorage.setItem(STORAGE_KEYS.ADMIN_REFRESH, res.refresh)
          authStore.setAdminSession(true)
          currentAdmin.value = res.user || null
          isLoggedIn.value = true
          await loadAllAdminData()
        } else if (res.status === 'expired' || res.status === 'consumed') {
          stopTgLoginPolling()
          tgLoginState.value = 'idle'
          loginError.value = 'Время ожидания входа истекло. Попробуйте снова.'
        }
      } catch (err) {
        if (err.status === 403 || err.status === 404) {
          stopTgLoginPolling()
          tgLoginState.value = 'idle'
          loginError.value = extractApiError(err, 'Этот Telegram-аккаунт не привязан к администратору.')
        }
      }
    }, 2000)
  } catch (err) {
    loginError.value = extractApiError(err, 'Не удалось начать вход через Telegram.')
  } finally {
    tgLoginLoading.value = false
  }
}

function logoutAdmin() {
  stopAgentsPolling()
  stopTgLoginPolling()
  localStorage.removeItem(STORAGE_KEYS.ADMIN_ACCESS)
  localStorage.removeItem(STORAGE_KEYS.ADMIN_REFRESH)
  authStore.setAdminSession(false)
  isLoggedIn.value = false
  currentAdmin.value = null
  canManageAdmins.value = false
  canCreateSuperusers.value = false
  adminUsers.value = []
  testResult.value = null
  printAgents.value = []
  adminApi.post('/admin/auth/logout/').catch(() => {})
}

async function saveSettings() {
  saving.value = true
  feedback.value = { type: '', message: '' }
  testResult.value = null
  try {
    const payload = {
      bot_username: form.bot_username.trim(),
      manager_chat_ids: form.manager_chat_ids.trim(),
      public_base_url: form.public_base_url.trim(),
      bot_mode: form.bot_mode,
      is_active: form.is_active,
    }
    if (form.bot_token.trim()) {
      payload.bot_token = form.bot_token.trim()
    }

    const data = await adminApi.put('/admin/telegram/settings/', payload)
    applyServerSettings(data)
    feedback.value = {
      type: 'success',
      message: data.webhook_status
        ? `Настройки сохранены. ${data.webhook_status}`
        : 'Настройки Telegram-бота успешно сохранены и применены.',
    }
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось сохранить настройки бота.'),
    }
  } finally {
    saving.value = false
  }
}

async function runConnectionTest() {
  testing.value = true
  feedback.value = { type: '', message: '' }
  testResult.value = null
  try {
    const data = await adminApi.post('/admin/telegram/test/')
    testResult.value = data
    feedback.value = {
      type: 'success',
      message: `Бот @${data.bot?.username} успешно отвечает!`,
    }
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      logoutAdmin()
      return
    }
    feedback.value = {
      type: 'error',
      message: extractApiError(err, 'Проверка подключения не удалась.'),
    }
  } finally {
    testing.value = false
  }
}

async function createAdminUser() {
  creatingUser.value = true
  userFeedback.value = { type: '', message: '' }
  createdCredentials.value = null
  try {
    const rawPassword = newUserForm.password.trim()
    const rawTgId = String(newUserForm.telegram_user_id || '').trim()
    const payload = {
      username: newUserForm.username.trim(),
      email: newUserForm.email.trim(),
      first_name: newUserForm.first_name.trim(),
      last_name: newUserForm.last_name.trim(),
      password: rawPassword,
      is_superuser: newUserForm.is_superuser,
    }
    if (rawTgId) {
      payload.telegram_user_id = Number(rawTgId)
    }
    const created = await adminApi.post('/admin/users/', payload)
    createdCredentials.value = {
      username: created.username,
      password: rawPassword,
      role: created.role_display || (created.is_superuser ? 'Суперадмин' : 'Менеджер продаж'),
    }
    newUserForm.username = ''
    newUserForm.email = ''
    newUserForm.first_name = ''
    newUserForm.last_name = ''
    newUserForm.password = ''
    newUserForm.telegram_user_id = ''
    newUserForm.is_superuser = false
    userFeedback.value = {
      type: 'success',
      message: `Аккаунт «${created.username}» (${createdCredentials.value.role}) создан!`,
    }
    await fetchAdminUsers()
  } catch (err) {
    userFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось создать аккаунт администратора.'),
    }
  } finally {
    creatingUser.value = false
  }
}

async function toggleUserActive(u) {
  userFeedback.value = { type: '', message: '' }
  try {
    await adminApi.patch(`/admin/users/${u.id}/`, { is_active: !u.is_active })
    await fetchAdminUsers()
  } catch (err) {
    userFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось изменить статус пользователя.'),
    }
  }
}

async function toggleUserRole(u) {
  userFeedback.value = { type: '', message: '' }
  try {
    await adminApi.patch(`/admin/users/${u.id}/`, { is_superuser: !u.is_superuser })
    await fetchAdminUsers()
  } catch (err) {
    userFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось изменить роль пользователя.'),
    }
  }
}

async function editUserTelegramId(u) {
  userFeedback.value = { type: '', message: '' }
  const currentVal = u.telegram_user_id ? String(u.telegram_user_id) : ''
  const input = window.prompt(
    `Введите Telegram User ID для «${u.username}» (узнать ID: команда /myid в боте).\nОставьте пустым, чтобы отвязать Telegram:`,
    currentVal,
  )
  if (input === null) return

  const cleaned = input.trim()
  let parsed = null
  if (cleaned !== '') {
    if (!/^\d+$/.test(cleaned)) {
      userFeedback.value = { type: 'error', message: 'Telegram ID должен состоять только из цифр.' }
      return
    }
    parsed = Number(cleaned)
  }

  try {
    await adminApi.patch(`/admin/users/${u.id}/`, { telegram_user_id: parsed })
    userFeedback.value = {
      type: 'success',
      message: parsed
        ? `Telegram ID ${parsed} привязан к «${u.username}». Теперь возможен вход через Telegram.`
        : `Telegram ID отвязан от «${u.username}».`,
    }
    await fetchAdminUsers()
  } catch (err) {
    userFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось обновить Telegram ID.'),
    }
  }
}

async function deleteAdminUser(u) {
  if (!window.confirm(`Удалить администратора «${u.username}»?`)) return
  userFeedback.value = { type: '', message: '' }
  try {
    await adminApi.delete(`/admin/users/${u.id}/`)
    userFeedback.value = { type: 'success', message: `Аккаунт «${u.username}» удалён.` }
    await fetchAdminUsers()
  } catch (err) {
    userFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Не удалось удалить аккаунт.'),
    }
  }
}

onMounted(() => {
  if (isLoggedIn.value) {
    loadAllAdminData()
  }
})

onBeforeUnmount(() => {
  stopAgentsPolling()
  stopTgLoginPolling()
})
</script>

<template>
  <div class="max-w-5xl mx-auto px-4 py-8 sm:py-12">
    <!-- Admin Login -->
    <div
      v-if="!isLoggedIn"
      class="max-w-md mx-auto rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg p-6 sm:p-8 space-y-6"
    >
      <div class="text-center space-y-2">
        <div class="w-14 h-14 mx-auto rounded-2xl bg-stone-900 dark:bg-brand-600 text-white flex items-center justify-center">
          <Shield class="w-7 h-7" />
        </div>
        <h1 class="font-serif text-2xl font-semibold">Панель администратора</h1>
        <p class="text-sm text-stone-500 dark:text-stone-400">
          Вход для настройки Telegram-бота, администраторов и контроля печати
        </p>
      </div>

      <div
        v-if="loginError"
        class="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300 flex items-center gap-2"
      >
        <AlertCircle class="w-4 h-4 shrink-0" />
        <span>{{ loginError }}</span>
      </div>

      <form class="space-y-4" @submit.prevent="handleAdminLogin">
        <div>
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Логин администратора</label>
          <input
            v-model="loginForm.username"
            type="text"
            required
            autocomplete="username"
            placeholder="miramgazy"
            class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
          />
        </div>
        <div>
          <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Пароль</label>
          <input
            v-model="loginForm.password"
            type="password"
            required
            autocomplete="current-password"
            class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
          />
        </div>
        <button
          type="submit"
          :disabled="loginLoading"
          class="w-full py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60"
        >
          <Loader2 v-if="loginLoading" class="w-4 h-4 animate-spin" />
          <KeyRound v-else class="w-4 h-4" />
          <span>Войти по логину и паролю</span>
        </button>
      </form>

      <div class="relative flex items-center justify-center">
        <div class="border-t border-stone-200 dark:border-stone-800 w-full" />
        <span class="px-3 text-xs text-stone-400 bg-white dark:bg-stone-900 shrink-0">или</span>
        <div class="border-t border-stone-200 dark:border-stone-800 w-full" />
      </div>

      <div v-if="tgLoginState === 'waiting'" class="p-4 rounded-2xl bg-sky-50 dark:bg-sky-950/30 border border-sky-200 dark:border-sky-900 space-y-3 text-xs">
        <div class="flex items-center gap-2 font-semibold text-sky-800 dark:text-sky-300">
          <Loader2 class="w-4 h-4 animate-spin" />
          Ожидаем подтверждение в @{{ tgBotUsername }}...
        </div>
        <p class="text-stone-600 dark:text-stone-300">
          Нажмите «Старт» и «📱 Поделиться контактом» в боте. Вход сработает, если ваш Telegram ID привязан к аккаунту администратора.
        </p>
        <div class="flex gap-2">
          <a
            :href="tgDeepLink"
            target="_blank"
            rel="noopener noreferrer"
            class="flex-1 py-2 px-3 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-semibold text-center"
          >
            Открыть бота
          </a>
          <button
            type="button"
            class="py-2 px-3 rounded-xl border border-stone-300 dark:border-stone-700 text-stone-600 dark:text-stone-300"
            @click="stopTgLoginPolling(); tgLoginState = 'idle'"
          >
            Отмена
          </button>
        </div>
      </div>

      <button
        v-else
        type="button"
        :disabled="tgLoginLoading"
        class="w-full py-3 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
        @click="startAdminTelegramLogin"
      >
        <Loader2 v-if="tgLoginLoading" class="w-4 h-4 animate-spin" />
        <Send v-else class="w-4 h-4" />
        <span>Войти через Telegram</span>
      </button>
    </div>

    <!-- Admin Dashboard -->
    <div
      v-else
      class="rounded-3xl bg-white dark:bg-stone-900 border border-stone-200/80 dark:border-stone-800 shadow-lg p-6 sm:p-8 space-y-6"
    >
      <!-- Top Header -->
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="flex items-center gap-3">
          <div class="w-12 h-12 rounded-2xl bg-stone-900 dark:bg-brand-600 text-white flex items-center justify-center">
            <Shield class="w-6 h-6" />
          </div>
          <div>
            <h1 class="font-serif text-2xl font-semibold">Панель администратора</h1>
            <div class="mt-0.5 flex items-center gap-2 text-xs text-stone-500 dark:text-stone-400">
              <span v-if="currentAdmin" class="font-medium text-stone-800 dark:text-stone-200">
                {{ currentAdmin.username }}
              </span>
              <span
                v-if="currentAdmin"
                class="px-2 py-0.5 rounded-full text-[11px] font-semibold"
                :class="
                  currentAdmin.is_superuser
                    ? 'bg-brand-100 dark:bg-brand-900/40 text-brand-800 dark:text-brand-300'
                    : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300'
                "
              >
                {{ currentAdmin.role_display || (currentAdmin.is_superuser ? 'Суперадмин' : 'Менеджер продаж') }}
              </span>
            </div>
          </div>
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <a
            href="/administrator/"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-stone-200 dark:border-stone-700 text-xs font-medium hover:bg-stone-100 dark:hover:bg-stone-800"
          >
            Django Admin (заказы, категории, товары)
            <ExternalLink class="w-3.5 h-3.5" />
          </a>
          <button
            type="button"
            class="p-2 rounded-xl border border-stone-200 dark:border-stone-700 text-stone-500 hover:text-red-500"
            title="Выйти"
            @click="logoutAdmin"
          >
            <LogOut class="w-4 h-4" />
          </button>
        </div>
      </div>

      <!-- Navigation Tabs (horizontally scrollable on mobile) -->
      <div class="flex flex-nowrap overflow-x-auto no-scrollbar gap-2 border-b border-stone-200 dark:border-stone-800 pb-3 -mx-1 px-1">
        <button
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'orders'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'orders'"
        >
          <Package class="w-4 h-4" />
          Заказы
        </button>

        <button
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'reviews'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'reviews'"
        >
          <MessageSquareText class="w-4 h-4" />
          Модерация отзывов
          <span
            v-if="pendingReviewsCount > 0"
            class="px-1.5 py-0.5 rounded-full text-[11px] font-bold"
            :class="activeTab === 'reviews' ? 'bg-white/20 text-white' : 'bg-amber-500 text-white'"
          >
            {{ pendingReviewsCount }}
          </span>
        </button>

        <button
          v-if="isSuperuser"
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'telegram'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'telegram'"
        >
          <Bot class="w-4 h-4" />
          Telegram-бот
        </button>

        <button
          v-if="isSuperuser"
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'socials'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'socials'"
        >
          <Share2 class="w-4 h-4" />
          Магазин и соцсети
        </button>

        <button
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'users'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'users'"
        >
          <Users class="w-4 h-4" />
          {{ isSuperuser ? 'Администраторы и менеджеры' : 'Менеджеры продаж' }}
          <span
            v-if="adminUsers.length"
            class="px-1.5 py-0.5 rounded-full text-[11px] bg-white/20"
          >
            {{ adminUsers.length }}
          </span>
        </button>

        <button
          v-if="isSuperuser"
          type="button"
          class="shrink-0 inline-flex items-center gap-2 px-3.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-medium transition-colors"
          :class="
            activeTab === 'printers'
              ? 'bg-stone-900 dark:bg-brand-600 text-white shadow-sm'
              : 'bg-stone-100 dark:bg-stone-800 text-stone-700 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-stone-700'
          "
          @click="activeTab = 'printers'"
        >
          <Printer class="w-4 h-4" />
          Агенты печати
          <span
            v-if="printAgents.length"
            class="px-1.5 py-0.5 rounded-full text-[11px] bg-white/20"
          >
            {{ printAgents.filter((a) => a.is_online).length }}/{{ printAgents.length }}
          </span>
        </button>
      </div>

      <!-- TAB 0: ORDERS (Sales Managers + Superadmins) -->
      <AdminOrdersTab v-if="activeTab === 'orders'" @unauthorized="logoutAdmin" />

      <!-- TAB 0.5: REVIEWS MODERATION (Sales Managers + Superadmins) -->
      <AdminReviewsTab
        v-else-if="activeTab === 'reviews'"
        :is-superuser="isSuperuser"
        @unauthorized="logoutAdmin"
        @counts-updated="(c) => (pendingReviewsCount = Number(c?.pending || 0))"
      />

      <!-- TAB 1: TELEGRAM BOT -->
      <section v-else-if="activeTab === 'telegram' && isSuperuser" class="space-y-5">
        <div class="flex items-center justify-between flex-wrap gap-2">
          <div class="flex items-center gap-2 text-xs">
            <span
              class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full font-semibold"
              :class="
                botMeta.is_configured
                  ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300'
                  : 'bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300'
              "
            >
              {{ botMeta.is_configured ? '● Бот подключён и активен' : '● Требуется настройка бота' }}
            </span>
            <span v-if="botMeta.has_token" class="text-stone-500 font-mono">
              Токен: {{ botMeta.masked_token }}
            </span>
          </div>
        </div>

        <div v-if="settingsLoading" class="py-10 text-center text-stone-400">
          <Loader2 class="w-6 h-6 animate-spin mx-auto mb-2" />
          <p class="text-sm">Загружаем настройки...</p>
        </div>

        <template v-else>
          <div
            v-if="feedback.message"
            class="p-4 rounded-2xl text-sm flex items-start gap-2.5 border"
            :class="
              feedback.type === 'success'
                ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-900 text-emerald-800 dark:text-emerald-200'
                : 'bg-red-50 dark:bg-red-950/50 border-red-200 dark:border-red-900 text-red-700 dark:text-red-300'
            "
          >
            <CheckCircle2 v-if="feedback.type === 'success'" class="w-5 h-5 shrink-0 mt-0.5" />
            <AlertCircle v-else class="w-5 h-5 shrink-0 mt-0.5" />
            <span>{{ feedback.message }}</span>
          </div>

          <form class="space-y-4" @submit.prevent="saveSettings">
            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                Токен Telegram-бота (от @BotFather)
              </label>
              <div class="relative">
                <input
                  v-model="form.bot_token"
                  :type="showBotToken ? 'text' : 'password'"
                  :placeholder="botMeta.has_token ? `Сохранён (${botMeta.masked_token}) — введите новый, чтобы заменить` : '123456789:AAH...'"
                  class="w-full pl-3.5 pr-10 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm font-mono focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
                <button
                  type="button"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-stone-400 hover:text-stone-700 dark:hover:text-stone-200"
                  :title="showBotToken ? 'Скрыть' : 'Показать'"
                  @click="showBotToken = !showBotToken"
                >
                  <EyeOff v-if="showBotToken" class="w-4 h-4" />
                  <Eye v-else class="w-4 h-4" />
                </button>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Название / Username бота (без @)
                </label>
                <input
                  v-model="form.bot_username"
                  type="text"
                  placeholder="Автоопределение через getMe"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>

              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Режим работы
                </label>
                <select
                  v-model="form.bot_mode"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                >
                  <option value="polling">Long Polling (локально / без HTTPS)</option>
                  <option value="webhook">Webhook (продакшен HTTPS)</option>
                </select>
              </div>
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                Chat ID менеджеров (через запятую)
              </label>
              <input
                v-model="form.manager_chat_ids"
                type="text"
                placeholder="123456789, 987654321"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm font-mono focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
              <p class="mt-1 text-[11px] text-stone-500 dark:text-stone-400">
                Отправьте команду <code class="px-1 py-0.5 rounded bg-stone-100 dark:bg-stone-800">/myid</code> вашему боту, чтобы узнать Chat ID для уведомлений о заказах.
              </p>
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                Публичный URL сайта (для Webhook и кнопки возврата)
              </label>
              <input
                v-model="form.public_base_url"
                type="url"
                placeholder="https://catalog.medinamoda.kz"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
              <p v-if="botMeta.webhook_url" class="mt-1 text-[11px] text-stone-500 dark:text-stone-400">
                Endpoint webhook: <code class="font-mono">{{ botMeta.webhook_url }}</code>
              </p>
            </div>

            <label class="flex items-center gap-2.5 text-sm text-stone-700 dark:text-stone-300 cursor-pointer select-none">
              <input
                v-model="form.is_active"
                type="checkbox"
                class="w-4 h-4 rounded border-stone-300 text-brand-600 focus:ring-brand-500"
              />
              <span>Бот активен (авторизация клиентов и уведомления о заказах)</span>
            </label>

            <div class="pt-2 flex flex-col sm:flex-row gap-3">
              <button
                type="submit"
                :disabled="saving"
                class="flex-1 py-3 px-4 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
              >
                <Loader2 v-if="saving" class="w-4 h-4 animate-spin" />
                <Save v-else class="w-4 h-4" />
                <span>Сохранить и подключить бота</span>
              </button>

              <button
                type="button"
                :disabled="testing || !botMeta.has_token"
                class="py-3 px-4 rounded-xl border border-sky-300 dark:border-sky-800 bg-sky-50 dark:bg-sky-950/30 text-sky-700 dark:text-sky-300 hover:bg-sky-100 dark:hover:bg-sky-900/50 font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
                @click="runConnectionTest"
              >
                <Loader2 v-if="testing" class="w-4 h-4 animate-spin" />
                <Send v-else class="w-4 h-4" />
                <span>Проверить и отправить тест</span>
              </button>
            </div>
          </form>

          <div
            v-if="testResult"
            class="p-4 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 text-xs space-y-2"
          >
            <div class="font-semibold text-stone-800 dark:text-stone-100">
              Результат проверки: @{{ testResult.bot?.username }} (ID: {{ testResult.bot?.id }})
            </div>
            <div v-if="testResult.managers?.length" class="space-y-1">
              <div
                v-for="m in testResult.managers"
                :key="m.chat_id"
                class="flex items-center justify-between"
              >
                <span class="font-mono">Chat ID {{ m.chat_id }}</span>
                <span :class="m.ok ? 'text-emerald-600 font-medium' : 'text-red-500'">
                  {{ m.ok ? 'Доставлено ✅' : `Ошибка: ${m.error}` }}
                </span>
              </div>
            </div>
            <div v-else class="text-stone-500">
              Chat ID менеджеров не указаны — проверено только подключение к боту.
            </div>
          </div>
        </template>
      </section>

      <!-- TAB 2: STORE PICKUP ADDRESS & SOCIALS -->
      <section v-else-if="activeTab === 'socials' && isSuperuser" class="space-y-5">
        <div>
          <h2 class="font-serif text-lg font-semibold">Адрес самовывоза и соцсети</h2>
          <p class="text-xs text-stone-500 dark:text-stone-400">
            Укажите адрес заведения для самовывоза и ссылки на соцсети — все изменения применяются на сайте сразу после сохранения.
          </p>
        </div>

        <div
          v-if="socialsFeedback.message"
          class="p-3.5 rounded-2xl text-sm flex items-start gap-2.5 border"
          :class="
            socialsFeedback.type === 'success'
              ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-900 text-emerald-800 dark:text-emerald-200'
              : 'bg-red-50 dark:bg-red-950/50 border-red-200 dark:border-red-900 text-red-700 dark:text-red-300'
          "
        >
          <CheckCircle2 v-if="socialsFeedback.type === 'success'" class="w-4 h-4 shrink-0 mt-0.5" />
          <AlertCircle v-else class="w-4 h-4 shrink-0 mt-0.5" />
          <span>{{ socialsFeedback.message }}</span>
        </div>

        <form class="space-y-6" @submit.prevent="saveStoreSocials">
          <!-- Pickup Address Block -->
          <div class="p-4 sm:p-5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200/80 dark:border-stone-800 space-y-4">
            <div class="flex items-center gap-2">
              <MapPin class="w-4 h-4 text-brand-600 dark:text-brand-400 shrink-0" />
              <h3 class="text-sm font-semibold text-stone-900 dark:text-stone-100">
                Пункт самовывоза
              </h3>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div class="sm:col-span-2">
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Город *
                </label>
                <input
                  v-model="socialsForm.pickup_city"
                  type="text"
                  required
                  placeholder="Например: Алматы"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>

              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Индекс (необязательно)
                </label>
                <input
                  v-model="socialsForm.pickup_postal_code"
                  type="text"
                  placeholder="050000"
                  class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                Адрес заведения (улица, дом, название магазина) *
              </label>
              <input
                v-model="socialsForm.pickup_address"
                type="text"
                required
                placeholder="ул. Пушкина 2, магазин Medina_style"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
              <p class="mt-1.5 text-[11px] text-stone-500 dark:text-stone-400">
                Так адрес увидят клиенты:
                <span class="font-medium text-stone-700 dark:text-stone-200">
                  {{
                    [
                      socialsForm.pickup_city.trim() ? `г. ${socialsForm.pickup_city.trim()}` : '',
                      socialsForm.pickup_postal_code.trim(),
                      socialsForm.pickup_address.trim(),
                    ]
                      .filter(Boolean)
                      .join(', ')
                  }}
                </span>
              </p>
            </div>
          </div>

          <!-- Socials & WhatsApp Block -->
          <div class="space-y-4">
            <div>
              <h3 class="text-sm font-semibold text-stone-900 dark:text-stone-100">
                Соцсети и WhatsApp
              </h3>
              <p class="text-[11px] text-stone-500 dark:text-stone-400">
                Если поле заполнено — иконка автоматически появляется на сайте. Если очистить поле — иконка скроется.
              </p>
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                Instagram (ссылка или @username)
              </label>
              <input
                v-model="socialsForm.instagram_url"
                type="text"
                placeholder="https://instagram.com/medina_moda или @medina_moda"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                TikTok (ссылка или @username)
              </label>
              <input
                v-model="socialsForm.tiktok_url"
                type="text"
                placeholder="https://www.tiktok.com/@medina_moda или @medina_moda"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
            </div>

            <div>
              <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                WhatsApp (номер телефона или ссылка wa.me)
              </label>
              <input
                v-model="socialsForm.whatsapp_phone"
                type="text"
                placeholder="+7 701 555 44 33"
                class="w-full px-3.5 py-2.5 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-950 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
              />
              <p v-if="socialsForm.whatsapp_url" class="mt-1 text-[11px] text-stone-500 dark:text-stone-400">
                Ссылка на чат: <code class="font-mono">{{ socialsForm.whatsapp_url }}</code>
              </p>
            </div>
          </div>

          <button
            type="submit"
            :disabled="socialsSaving"
            class="w-full sm:w-auto px-5 py-3 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition-colors"
          >
            <Loader2 v-if="socialsSaving" class="w-4 h-4 animate-spin" />
            <Save v-else class="w-4 h-4" />
            <span>Сохранить настройки магазина</span>
          </button>
        </form>
      </section>

      <!-- TAB 3: ADMIN ACCOUNTS -->
      <section v-else-if="activeTab === 'users'" class="space-y-6">
        <div
          v-if="!canManageAdmins"
          class="p-5 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-sm text-amber-800 dark:text-amber-200"
        >
          Создавать и управлять аккаунтами администраторов может только главный администратор (суперадмин).
        </div>

        <template v-else>
          <div
            v-if="userFeedback.message"
            class="p-3.5 rounded-2xl text-sm flex items-start gap-2.5 border"
            :class="
              userFeedback.type === 'success'
                ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-900 text-emerald-800 dark:text-emerald-200'
                : 'bg-red-50 dark:bg-red-950/50 border-red-200 dark:border-red-900 text-red-700 dark:text-red-300'
            "
          >
            <CheckCircle2 v-if="userFeedback.type === 'success'" class="w-4 h-4 shrink-0 mt-0.5" />
            <AlertCircle v-else class="w-4 h-4 shrink-0 mt-0.5" />
            <span>{{ userFeedback.message }}</span>
          </div>

          <!-- Newly created credentials box -->
          <div
            v-if="createdCredentials"
            class="p-4 rounded-2xl bg-brand-50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900/60 text-sm space-y-2"
          >
            <div class="font-semibold text-stone-900 dark:text-stone-100">
              Данные нового аккаунта ({{ createdCredentials.role }}) — сохраните и передайте сотруднику:
            </div>
            <div class="flex flex-wrap items-center gap-3 font-mono text-xs">
              <span>Логин: <strong>{{ createdCredentials.username }}</strong></span>
              <span>Пароль: <strong>{{ createdCredentials.password }}</strong></span>
              <button
                type="button"
                class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-stone-900 dark:bg-brand-600 text-white text-xs font-sans"
                @click="copyText(`Логин: ${createdCredentials.username}\nПароль: ${createdCredentials.password}`)"
              >
                <Copy class="w-3.5 h-3.5" />
                Скопировать
              </button>
            </div>
          </div>

          <!-- Create new admin form -->
          <form
            class="p-5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 space-y-4"
            @submit.prevent="createAdminUser"
          >
            <div class="flex items-center gap-2 font-semibold text-sm">
              <UserPlus class="w-4 h-4 text-brand-600 dark:text-brand-400" />
              {{ canCreateSuperusers ? 'Создать новый аккаунт для админ-панели' : 'Добавить нового менеджера продаж' }}
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Логин *</label>
                <input
                  v-model="newUserForm.username"
                  type="text"
                  required
                  placeholder="manager1"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Email</label>
                <input
                  v-model="newUserForm.email"
                  type="email"
                  placeholder="manager@medinamoda.kz"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Имя</label>
                <input
                  v-model="newUserForm.first_name"
                  type="text"
                  placeholder="Имя"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <div>
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">Фамилия</label>
                <input
                  v-model="newUserForm.last_name"
                  type="text"
                  placeholder="Фамилия"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <div class="sm:col-span-2">
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Telegram User ID (для входа через Telegram и доступа к сканеру /scanner в боте)
                </label>
                <input
                  v-model="newUserForm.telegram_user_id"
                  type="text"
                  inputmode="numeric"
                  placeholder="Например: 123456789 (узнать: команда /myid в боте)"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm font-mono focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
              <div class="sm:col-span-2">
                <label class="block text-xs font-medium text-stone-600 dark:text-stone-300 mb-1">
                  Пароль (минимум 8 символов) *
                </label>
                <input
                  v-model="newUserForm.password"
                  type="text"
                  required
                  minlength="8"
                  placeholder="Введите или сгенерируйте пароль"
                  class="w-full px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-sm font-mono focus:ring-2 focus:ring-brand-500 focus:outline-none"
                />
              </div>
              <button
                type="button"
                class="py-2 px-3 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 hover:bg-stone-100 dark:hover:bg-stone-800 text-xs font-medium flex items-center justify-center gap-1.5 h-[38px]"
                @click="generateStrongPassword"
              >
                <Sparkles class="w-3.5 h-3.5 text-brand-500" />
                Сгенерировать
              </button>
            </div>

            <label
              v-if="canCreateSuperusers"
              class="flex items-start gap-2.5 text-xs text-stone-600 dark:text-stone-300 cursor-pointer select-none"
            >
              <input
                v-model="newUserForm.is_superuser"
                type="checkbox"
                class="mt-0.5 w-4 h-4 rounded border-stone-300 text-brand-600 focus:ring-brand-500"
              />
              <span>
                <strong>Выдать права Суперадмина</strong> (полный доступ ко всем настройкам бота, соцсетям, агентам печати и удалению аккаунтов).
                Без галочки создаётся <strong>Менеджер продаж</strong> (заказы, категории, товары, добавление менеджеров и доступ к Telegram-сканеру).
              </span>
            </label>
            <p v-else class="text-xs text-stone-500 dark:text-stone-400">
              Новый сотрудник получит роль <strong>Менеджер продаж</strong>: просмотр и обработка заказов, категории, товары, добавление других менеджеров и доступ к Telegram-сканеру (при указании Telegram ID).
            </p>

            <button
              type="submit"
              :disabled="creatingUser"
              class="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-stone-900 dark:bg-brand-600 hover:bg-stone-800 dark:hover:bg-brand-500 text-white text-sm font-semibold flex items-center justify-center gap-2 disabled:opacity-60"
            >
              <Loader2 v-if="creatingUser" class="w-4 h-4 animate-spin" />
              <UserPlus v-else class="w-4 h-4" />
              Создать аккаунт
            </button>
          </form>

          <!-- Admin Users List -->
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <h2 class="text-sm font-semibold">Аккаунты админ-панели ({{ adminUsers.length }})</h2>
              <button
                type="button"
                class="inline-flex items-center gap-1 text-xs text-stone-500 hover:text-stone-900 dark:hover:text-white"
                @click="fetchAdminUsers"
              >
                <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': usersLoading }" />
                Обновить
              </button>
            </div>

            <div class="space-y-2.5">
              <div
                v-for="u in adminUsers"
                :key="u.id"
                class="p-3.5 rounded-2xl border border-stone-200 dark:border-stone-800 bg-stone-50/70 dark:bg-stone-950/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
              >
                <div class="space-y-1">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="font-semibold text-sm text-stone-900 dark:text-stone-100">{{ u.username }}</span>
                    <span
                      class="px-2 py-0.5 rounded-full text-[11px] font-semibold"
                      :class="
                        u.is_superuser
                          ? 'bg-brand-100 dark:bg-brand-900/40 text-brand-800 dark:text-brand-300'
                          : 'bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300'
                      "
                    >
                      {{ u.role_display || (u.is_superuser ? 'Суперадмин' : 'Менеджер продаж') }}
                    </span>
                    <span
                      class="px-2 py-0.5 rounded-full text-[11px] font-medium"
                      :class="
                        u.is_active
                          ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300'
                          : 'bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300'
                      "
                    >
                      {{ u.is_active ? 'Активен' : 'Заблокирован' }}
                    </span>
                    <span v-if="currentAdmin && u.id === currentAdmin.id" class="text-stone-400">(вы)</span>
                  </div>
                  <div class="text-stone-500 dark:text-stone-400">
                    <span v-if="u.first_name || u.last_name">{{ [u.first_name, u.last_name].filter(Boolean).join(' ') }}</span>
                    <span v-if="u.email"> • {{ u.email }}</span>
                    <span v-if="u.telegram_user_id" class="text-sky-600 dark:text-sky-400 font-mono">
                      • TG ID: {{ u.telegram_user_id }}
                    </span>
                    <span v-else class="text-stone-400"> • TG ID не привязан</span>
                    <span v-if="u.last_login"> • Вход: {{ formatDateTime(u.last_login) }}</span>
                  </div>
                </div>

                <div class="flex items-center gap-1.5 flex-wrap">
                  <button
                    type="button"
                    class="px-2.5 py-1.5 rounded-lg border border-sky-200 dark:border-sky-800 text-sky-700 dark:text-sky-300 hover:bg-sky-50 dark:hover:bg-sky-950/40 font-medium"
                    @click="editUserTelegramId(u)"
                  >
                    {{ u.telegram_user_id ? 'Изменить TG ID' : 'Привязать TG ID' }}
                  </button>
                  <template v-if="!currentAdmin || u.id !== currentAdmin.id">
                    <button
                      v-if="canCreateSuperusers"
                      type="button"
                      class="px-2.5 py-1.5 rounded-lg border border-stone-200 dark:border-stone-700 hover:bg-stone-100 dark:hover:bg-stone-800 font-medium"
                      @click="toggleUserRole(u)"
                    >
                      {{ u.is_superuser ? 'Сделать менеджером продаж' : 'Сделать суперадмином' }}
                    </button>
                    <button
                      type="button"
                      class="px-2.5 py-1.5 rounded-lg border border-stone-200 dark:border-stone-700 hover:bg-stone-100 dark:hover:bg-stone-800 font-medium"
                      @click="toggleUserActive(u)"
                    >
                      {{ u.is_active ? 'Заблокировать' : 'Активировать' }}
                    </button>
                    <button
                      v-if="canCreateSuperusers"
                      type="button"
                      class="p-1.5 rounded-lg border border-red-200 dark:border-red-900/60 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40"
                      title="Удалить"
                      @click="deleteAdminUser(u)"
                    >
                      <Trash2 class="w-3.5 h-3.5" />
                    </button>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </template>
      </section>

      <!-- TAB 4: PRINT AGENTS -->
      <section v-else-if="activeTab === 'printers' && isSuperuser" class="space-y-4">
        <div class="flex items-center justify-between gap-2">
          <div>
            <h2 class="font-serif text-lg font-semibold">Агенты печати накладных</h2>
            <p class="text-xs text-stone-500 dark:text-stone-400">
              Обновляется автоматически каждые 15 секунд
            </p>
          </div>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-stone-200 dark:border-stone-700 text-xs font-medium hover:bg-stone-100 dark:hover:bg-stone-800"
            @click="fetchPrintAgents"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': agentsLoading }" />
            Обновить
          </button>
        </div>

        <div
          v-if="!printAgents.length"
          class="p-6 rounded-2xl border border-dashed border-stone-200 dark:border-stone-800 text-xs text-stone-500 text-center"
        >
          Ни один агент печати ещё не подключался к базе данных.
        </div>

        <div v-else class="space-y-2.5">
          <div
            v-for="agent in printAgents"
            :key="agent.id"
            class="p-3.5 rounded-2xl bg-stone-50 dark:bg-stone-950 border border-stone-200 dark:border-stone-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 text-xs"
          >
            <div class="space-y-1">
              <div class="flex items-center gap-2 flex-wrap">
                <span
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-semibold"
                  :class="
                    agent.effective_status === 'online'
                      ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300'
                      : agent.effective_status === 'error'
                        ? 'bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300'
                        : 'bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300'
                  "
                >
                  {{
                    agent.effective_status === 'online'
                      ? '● Онлайн'
                      : agent.effective_status === 'error'
                        ? '● Ошибка'
                        : '● Оффлайн'
                  }}
                </span>
                <span class="font-semibold text-sm text-stone-900 dark:text-stone-100">{{ agent.name }}</span>
                <span v-if="agent.hostname" class="text-stone-400">({{ agent.hostname }})</span>
              </div>
              <div class="text-stone-600 dark:text-stone-400">
                <span>
                  {{ agent.print_mode === 'label' ? `Этикетка ${agent.label_size || ''}` : 'Чековый принтер' }}
                </span>
                <span v-if="agent.printer_name"> • {{ agent.printer_name }}</span>
                <span> • Автопечать: {{ agent.auto_print_enabled ? 'Вкл' : 'Выкл' }}</span>
                <span> • Напечатано: {{ agent.printed_count }}</span>
              </div>
              <div v-if="agent.last_error" class="text-red-600 dark:text-red-400">
                Ошибка: {{ agent.last_error }}
              </div>
            </div>
            <div class="text-stone-400 whitespace-nowrap">
              Сигнал: {{ agent.last_heartbeat_at ? formatDateTime(agent.last_heartbeat_at) : '—' }}
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
