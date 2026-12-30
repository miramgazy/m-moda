<template>
  <div class="app-shell">
    <!-- Loading / Auth verification -->
    <div v-if="step === 'authenticating'" class="center-screen">
      <div class="spinner" />
      <h1 class="screen-title">Проверка доступа…</h1>
      <p class="screen-sub">Подтверждаем права менеджера через Telegram</p>
    </div>

    <!-- Access Denied -->
    <div v-else-if="step === 'denied'" class="center-screen">
      <div class="icon-badge danger">⛔</div>
      <h1 class="screen-title">Доступ запрещён</h1>
      <p class="screen-sub">{{ authError }}</p>
      <div v-if="deniedTelegramId" class="id-chip">
        Ваш Telegram ID: <code>{{ deniedTelegramId }}</code>
      </div>
      <button type="button" class="btn secondary" @click="tg.close()">
        Закрыть
      </button>
    </div>

    <!-- Authorized Scanner Workspace -->
    <template v-else>
      <header class="topbar">
        <div class="topbar-left">
          <div class="brand-title">MEDINA MODA • Сканер</div>
          <div v-if="manager" class="manager-meta">
            {{ manager.username }} • {{ manager.role_display }}
          </div>
        </div>
        <div class="step-badge">
          <template v-if="step === 'scan_order'">Шаг 1 / 2</template>
          <template v-else-if="step === 'order_preview'">Заказ</template>
          <template v-else-if="step === 'scan_tracking'">Шаг 2 / 2</template>
          <template v-else-if="step === 'confirm'">Проверка</template>
          <template v-else>Готово</template>
        </div>
      </header>

      <!-- Global inline alert -->
      <div v-if="errorBanner" class="alert-banner">
        <span>⚠️ {{ errorBanner }}</span>
        <button type="button" class="alert-close" @click="errorBanner = ''">✕</button>
      </div>

      <!-- STEP 1: SCAN ORDER QR/BARCODE -->
      <section v-if="step === 'scan_order'" class="step-pane">
        <div class="step-header">
          <h2>1. Отсканируйте заказ</h2>
          <p>Наведите камеру на QR-код заказа на накладной (например, MM-20261230-XXXX)</p>
        </div>

        <QrScanner
          v-if="!manualMode"
          hint="Наведите на QR-код заказа на чеке"
          :paused="busy"
          @detect="handleOrderScanned"
        />

        <form v-else class="manual-card" @submit.prevent="submitManualOrder">
          <label class="field-label">Номер заказа</label>
          <input
            v-model="manualOrderInput"
            type="text"
            placeholder="MM-20261230-XXXX"
            autocomplete="off"
            autocapitalize="characters"
            required
            class="text-input mono"
          />
          <button type="submit" class="btn primary" :disabled="busy || !manualOrderInput.trim()">
            {{ busy ? 'Поиск заказа…' : 'Найти заказ' }}
          </button>
        </form>

        <div class="bottom-actions">
          <button type="button" class="btn secondary" @click="toggleManualMode">
            {{ manualMode ? '📷 Вернуться к камере' : '⌨️ Ввести номер заказа вручную' }}
          </button>
        </div>
      </section>

      <!-- STEP 1.5: ORDER PREVIEW BEFORE SCANNING TRACKING -->
      <section v-else-if="step === 'order_preview' && currentOrder" class="step-pane scroll-pane">
        <div class="confirm-card">
          <div class="order-mini-top">
            <div>
              <div class="field-label">Найденный заказ</div>
              <div class="order-num large">{{ currentOrder.order_number }}</div>
            </div>
            <span class="status-pill-inline">{{ currentOrder.status_display }}</span>
          </div>

          <div class="divider" />

          <div class="confirm-section">
            <div class="field-label">Клиент и доставка</div>
            <div class="order-sub">
              <strong>{{ currentOrder.customer_name }}</strong> • {{ currentOrder.customer_phone }}
            </div>
            <div class="order-addr">
              {{ currentOrder.delivery_type === 'pickup' ? 'Самовывоз' : 'Доставка' }}:
              {{ formatAddress(currentOrder) }}
            </div>
          </div>

          <div v-if="currentOrder.items?.length" class="confirm-section">
            <div class="field-label">Состав заказа</div>
            <div class="order-items">
              <div v-for="item in currentOrder.items" :key="item.id" class="order-item-row">
                <span>
                  {{ item.product_name }}
                  <span v-if="item.selected_color || item.selected_size" class="item-variant">
                    ({{ [item.selected_color, item.selected_size].filter(Boolean).join(', ') }})
                  </span>
                  × {{ item.quantity }}
                </span>
                <span class="item-price">{{ formatMoney(item.total_price) }}</span>
              </div>
            </div>
          </div>

          <div class="divider" />

          <div class="summary-row total-row">
            <span>Итого по заказу:</span>
            <strong>{{ formatMoney(currentOrder.total_amount) }}</strong>
          </div>

          <div v-if="currentOrder.tracking_number" class="warn-strip">
            Трек-номер уже присвоен: <code>{{ currentOrder.tracking_number }}</code>
          </div>
        </div>

        <div class="bottom-actions stack">
          <button type="button" class="btn primary" @click="startTrackingScan">
            {{
              currentOrder.tracking_number
                ? '📦 Изменить трек-номер'
                : '📦 Присвоить трек-номер'
            }}
          </button>
          <button type="button" class="btn secondary" @click="resetToStep1">
            ← Сканировать другой заказ
          </button>
        </div>
      </section>

      <!-- STEP 2: SCAN TRACKING BARCODE -->
      <section v-else-if="step === 'scan_tracking' && currentOrder" class="step-pane">
        <div class="order-mini-card">
          <div class="order-mini-top">
            <div>
              <div class="order-num">{{ currentOrder.order_number }}</div>
              <div class="order-sub">
                {{ currentOrder.customer_name }} • {{ formatMoney(currentOrder.total_amount) }}
              </div>
              <div class="order-addr">
                {{ formatAddress(currentOrder) }}
              </div>
            </div>
            <button type="button" class="chip-btn" @click="backToOrderPreview">
              ← К заказу
            </button>
          </div>

          <div v-if="currentOrder.tracking_number" class="warn-strip">
            У заказа уже есть трек: <code>{{ currentOrder.tracking_number }}</code> (будет обновлён)
          </div>
        </div>

        <div class="step-header compact">
          <h2>2. Отсканируйте трек-код посылки</h2>
        </div>

        <QrScanner
          v-if="!manualMode"
          hint="Наведите на штрихкод трек-номера (например AP083440484KZ)"
          :wide-frame="true"
          :paused="busy"
          @detect="handleTrackingScanned"
        />

        <form v-else class="manual-card" @submit.prevent="submitManualTracking">
          <label class="field-label">Трек-номер посылки</label>
          <input
            v-model="manualTrackingInput"
            type="text"
            placeholder="AP083440484KZ"
            autocomplete="off"
            autocapitalize="characters"
            required
            class="text-input mono"
          />
          <button type="submit" class="btn primary" :disabled="!manualTrackingInput.trim()">
            Далее к подтверждению →
          </button>
        </form>

        <div class="bottom-actions">
          <button type="button" class="btn secondary" @click="toggleManualMode">
            {{ manualMode ? '📷 Вернуться к камере' : '⌨️ Ввести трек-код вручную' }}
          </button>
        </div>
      </section>

      <!-- STEP 3: CONFIRM & SEND TO CUSTOMER -->
      <section v-else-if="step === 'confirm' && currentOrder" class="step-pane scroll-pane">
        <div class="confirm-card">
          <div class="confirm-section">
            <div class="field-label">Заказ</div>
            <div class="order-num large">{{ currentOrder.order_number }}</div>
            <div class="order-sub">
              {{ currentOrder.customer_name }} • {{ currentOrder.customer_phone }}
            </div>
            <div class="order-addr">{{ formatAddress(currentOrder) }}</div>
            <div class="order-items" v-if="currentOrder.items?.length">
              <div v-for="item in currentOrder.items" :key="item.id" class="order-item-row">
                <span>{{ item.product_name }} × {{ item.quantity }}</span>
                <span>{{ formatMoney(item.total_price) }}</span>
              </div>
            </div>
          </div>

          <div class="divider" />

          <div class="confirm-section">
            <label class="field-label">Трек-номер (можно поправить при необходимости)</label>
            <input
              v-model="trackingNumber"
              type="text"
              autocomplete="off"
              autocapitalize="characters"
              class="text-input mono tracking-big"
            />
            <div class="link-preview">
              Ссылка клиенту:<br />
              <code>https://post.kz/services/postal/{{ cleanTrackingNumber }}</code>
            </div>
            <div class="status-note">
              Статус заказа автоматически изменится на <strong>«Отправлен»</strong>, а клиенту придёт сообщение в Telegram.
            </div>
          </div>
        </div>

        <div class="bottom-actions stack">
          <button
            type="button"
            class="btn success"
            :disabled="busy || cleanTrackingNumber.length < 5"
            @click="confirmAndSendTracking"
          >
            {{ busy ? 'Сохраняем и отправляем…' : '✅ Подтвердить и отправить клиенту' }}
          </button>
          <button
            type="button"
            class="btn secondary"
            :disabled="busy"
            @click="rescanTracking"
          >
            🔄 Пересканировать трек-код
          </button>
        </div>
      </section>

      <!-- STEP 4: SUCCESS -->
      <section v-else-if="step === 'success' && completedOrder" class="center-screen">
        <div class="icon-badge success">✅</div>
        <h1 class="screen-title">Трек-код присвоен!</h1>
        <p class="screen-sub">
          Заказ <strong>{{ completedOrder.order_number }}</strong> переведён в статус
          <strong>«{{ completedOrder.status_display }}»</strong>.
        </p>

        <div class="success-summary">
          <div class="summary-row">
            <span>Трек-номер:</span>
            <code>{{ completedOrder.tracking_number }}</code>
          </div>
          <div class="summary-row">
            <span>Telegram клиента:</span>
            <span :class="completedOrder.telegram_notified ? 'txt-ok' : 'txt-warn'">
              {{ completedOrder.telegram_notified ? 'Отправлено ✅' : completedOrder.telegram_message }}
            </span>
          </div>
          <button
            v-if="completedOrder.tracking_url"
            type="button"
            class="link-btn"
            @click="tg.openExternalLink(completedOrder.tracking_url)"
          >
            📍 Открыть на post.kz →
          </button>
        </div>

        <div class="bottom-actions stack full">
          <button type="button" class="btn primary" @click="resetToStep1">
            📷 Сканировать следующий заказ
          </button>
          <button type="button" class="btn secondary" @click="tg.close()">
            Закрыть сканер
          </button>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import QrScanner from './components/QrScanner.vue'
import { useTelegramWebApp } from './composables/useTelegramWebApp'

interface ManagerUser {
  id: number
  username: string
  role: string
  role_display: string
}

interface OrderItem {
  id: string
  product_name: string
  quantity: number
  selected_color?: string
  selected_size?: string
  total_price: string | number
}

interface OrderData {
  id: string
  order_number: string
  customer_name: string
  customer_phone: string
  status: string
  status_display: string
  delivery_type: string
  delivery_city: string
  delivery_postal_code: string
  delivery_address: string
  total_amount: string | number
  tracking_number: string
  tracking_url: string
  items: OrderItem[]
  telegram_notified?: boolean
  telegram_message?: string
}

type Step =
  | 'authenticating'
  | 'denied'
  | 'scan_order'
  | 'order_preview'
  | 'scan_tracking'
  | 'confirm'
  | 'success'

const tg = useTelegramWebApp()

const step = ref<Step>('authenticating')
const accessToken = ref('')
const manager = ref<ManagerUser | null>(null)
const authError = ref('')
const deniedTelegramId = ref<number | null>(null)

const busy = ref(false)
const errorBanner = ref('')
const manualMode = ref(false)
const manualOrderInput = ref('')
const manualTrackingInput = ref('')

const currentOrder = ref<OrderData | null>(null)
const trackingNumber = ref('')
const completedOrder = ref<OrderData | null>(null)

const cleanTrackingNumber = computed(() => trackingNumber.value.replace(/\s+/g, '').toUpperCase())

function formatMoney(value: string | number): string {
  const num = Number(value || 0)
  return `${Math.round(num).toLocaleString('ru-RU')} ₸`
}

function formatAddress(order: OrderData): string {
  const parts = [order.delivery_city, order.delivery_postal_code, order.delivery_address].filter(Boolean)
  if (!parts.length) return order.delivery_type === 'pickup' ? 'Самовывоз' : 'Адрес не указан'
  return parts.join(', ')
}

async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (accessToken.value) {
    headers.Authorization = `Bearer ${accessToken.value}`
  }

  const res = await fetch(`/api${path}`, { ...options, headers })
  const text = await res.text()
  let data: any = {}
  try {
    data = text ? JSON.parse(text) : {}
  } catch {
    const isHtml = text.trim().startsWith('<')
    data = {
      detail: isHtml
        ? `Ошибка сервера (HTTP ${res.status}). Проверьте отсканированный код.`
        : text || `Ошибка HTTP ${res.status}`,
    }
  }

  if (!res.ok) {
    const err = new Error(data?.detail || `Ошибка HTTP ${res.status}`) as Error & {
      status?: number
      payload?: any
    }
    err.status = res.status
    err.payload = data
    throw err
  }
  return data as T
}

async function authenticate() {
  step.value = 'authenticating'
  const initData = tg.getInitData()
  if (!initData) {
    authError.value =
      'Сканер можно запускать только из Telegram-бота (команда /scanner). Прямой вход из браузера отключён.'
    step.value = 'denied'
    return
  }

  try {
    const data = await apiRequest<{ access: string; user: ManagerUser }>('/scanner/auth/', {
      method: 'POST',
      body: JSON.stringify({ init_data: initData }),
    })
    accessToken.value = data.access
    manager.value = data.user
    step.value = 'scan_order'
  } catch (err: any) {
    authError.value =
      err?.message || 'Доступ к сканеру разрешён только менеджерам продаж и администраторам.'
    deniedTelegramId.value = err?.payload?.telegram_user_id || null
    tg.hapticNotification('error')
    step.value = 'denied'
  }
}

async function handleOrderScanned(rawValue: string) {
  if (busy.value) return
  const orderCode = rawValue.trim()
  if (!orderCode) return

  busy.value = true
  errorBanner.value = ''
  try {
    const order = await apiRequest<OrderData>(
      `/scanner/order/?code=${encodeURIComponent(orderCode)}`,
    )
    if (order.status === 'cancelled') {
      errorBanner.value = `Заказ ${order.order_number} отменён — трек-код присвоить нельзя.`
      tg.hapticNotification('error')
      return
    }
    currentOrder.value = order
    manualMode.value = false
    manualOrderInput.value = ''
    manualTrackingInput.value = ''
    trackingNumber.value = ''
    tg.hapticNotification('success')
    step.value = 'order_preview'
  } catch (err: any) {
    errorBanner.value = err?.message || `Заказ «${orderCode}» не найден.`
    tg.hapticNotification('error')
  } finally {
    busy.value = false
  }
}

function submitManualOrder() {
  handleOrderScanned(manualOrderInput.value)
}

function handleTrackingScanned(rawValue: string) {
  if (busy.value || !currentOrder.value) return
  const cleaned = rawValue.replace(/\s+/g, '').toUpperCase()
  if (cleaned.length < 5) {
    errorBanner.value = 'Трек-код слишком короткий. Попробуйте ещё раз.'
    tg.hapticNotification('warning')
    return
  }

  if (cleaned === currentOrder.value.order_number.toUpperCase() || cleaned.startsWith('MM-')) {
    errorBanner.value =
      'Вы снова отсканировали номер заказа. Наведите камеру на штрихкод трек-номера посылки!'
    tg.hapticNotification('warning')
    return
  }

  errorBanner.value = ''
  trackingNumber.value = cleaned
  manualMode.value = false
  tg.hapticNotification('success')
  step.value = 'confirm'
}

function submitManualTracking() {
  handleTrackingScanned(manualTrackingInput.value)
}

async function confirmAndSendTracking() {
  if (busy.value || !currentOrder.value) return
  const cleaned = cleanTrackingNumber.value
  if (cleaned.length < 5) {
    errorBanner.value = 'Введите корректный трек-номер (минимум 5 символов).'
    return
  }

  busy.value = true
  errorBanner.value = ''
  try {
    const updated = await apiRequest<OrderData>('/scanner/order/tracking/', {
      method: 'POST',
      body: JSON.stringify({
        order_number: currentOrder.value.order_number,
        tracking_number: cleaned,
      }),
    })
    completedOrder.value = updated
    tg.hapticNotification('success')
    step.value = 'success'
  } catch (err: any) {
    errorBanner.value = err?.message || 'Не удалось сохранить трек-номер.'
    tg.hapticNotification('error')
  } finally {
    busy.value = false
  }
}

function startTrackingScan() {
  errorBanner.value = ''
  manualMode.value = false
  manualTrackingInput.value = ''
  tg.hapticImpact('light')
  step.value = 'scan_tracking'
}

function backToOrderPreview() {
  errorBanner.value = ''
  manualMode.value = false
  step.value = 'order_preview'
}

function rescanTracking() {
  errorBanner.value = ''
  manualMode.value = false
  manualTrackingInput.value = trackingNumber.value
  step.value = 'scan_tracking'
}

function resetToStep1() {
  errorBanner.value = ''
  manualMode.value = false
  manualOrderInput.value = ''
  manualTrackingInput.value = ''
  currentOrder.value = null
  trackingNumber.value = ''
  completedOrder.value = null
  step.value = 'scan_order'
}

function toggleManualMode() {
  errorBanner.value = ''
  manualMode.value = !manualMode.value
}

onMounted(() => {
  tg.init()
  authenticate()
})
</script>

<style scoped>
.app-shell {
  min-height: 100dvh;
  max-width: 520px;
  margin: 0 auto;
  padding: max(12px, env(safe-area-inset-top)) 14px max(16px, env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 16px;
  background: var(--bg-secondary);
  border: 1px solid var(--border);
}

.brand-title {
  font-size: 14px;
  font-weight: 700;
}

.manager-meta {
  font-size: 12px;
  color: var(--hint);
  margin-top: 2px;
}

.step-badge {
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: rgba(37, 99, 235, 0.16);
  color: #60a5fa;
  white-space: nowrap;
}

.alert-banner {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 14px;
  border-radius: 14px;
  background: rgba(220, 38, 38, 0.16);
  border: 1px solid rgba(220, 38, 38, 0.4);
  color: #fca5a5;
  font-size: 13px;
  line-height: 1.35;
}

.alert-close {
  border: none;
  background: transparent;
  color: inherit;
  font-size: 15px;
  cursor: pointer;
  padding: 0 2px;
}

.step-pane {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.scroll-pane {
  justify-content: space-between;
}

.step-header h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
}

.step-header p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--hint);
  line-height: 1.35;
}

.step-header.compact h2 {
  font-size: 15px;
}

.order-mini-card,
.manual-card,
.confirm-card,
.success-summary {
  padding: 14px;
  border-radius: 16px;
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.order-mini-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.order-num {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 15px;
  font-weight: 700;
}

.order-num.large {
  font-size: 18px;
}

.order-sub {
  font-size: 13px;
  margin-top: 2px;
}

.order-addr {
  font-size: 12px;
  color: var(--hint);
  margin-top: 2px;
  line-height: 1.35;
}

.order-items {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
}

.order-item-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.item-variant {
  color: var(--hint);
}

.item-price {
  white-space: nowrap;
  font-weight: 600;
}

.status-pill-inline {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: rgba(56, 189, 248, 0.16);
  color: #38bdf8;
  white-space: nowrap;
}

.total-row {
  font-size: 15px;
}

.warn-strip {
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(217, 119, 6, 0.16);
  border: 1px solid rgba(217, 119, 6, 0.4);
  color: #fcd34d;
  font-size: 12px;
}

.chip-btn {
  padding: 7px 10px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: transparent;
  color: var(--text);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.field-label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--hint);
}

.text-input {
  width: 100%;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: var(--bg);
  color: var(--text);
  font-size: 16px;
  outline: none;
}

.text-input:focus {
  border-color: var(--accent);
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.tracking-big {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-align: center;
}

.divider {
  height: 1px;
  background: var(--border);
  margin: 4px 0;
}

.confirm-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.link-preview {
  font-size: 12px;
  color: var(--hint);
  word-break: break-all;
  padding: 8px 10px;
  border-radius: 10px;
  background: var(--bg);
  border: 1px solid var(--border);
}

.link-preview code {
  color: #60a5fa;
}

.status-note {
  font-size: 12px;
  color: var(--hint);
  line-height: 1.4;
}

.bottom-actions {
  display: flex;
  gap: 10px;
}

.bottom-actions.stack {
  flex-direction: column;
}

.bottom-actions.full {
  width: 100%;
}

.btn {
  width: 100%;
  padding: 14px 16px;
  border-radius: 14px;
  border: none;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.15s ease, transform 0.1s ease;
}

.btn:active {
  transform: scale(0.99);
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn.primary {
  background: var(--accent);
  color: var(--accent-text);
}

.btn.success {
  background: var(--success);
  color: #ffffff;
}

.btn.secondary {
  background: var(--bg-secondary);
  color: var(--text);
  border: 1px solid var(--border);
}

.center-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 14px;
  padding: 20px 8px;
}

.icon-badge {
  width: 64px;
  height: 64px;
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32px;
}

.icon-badge.danger {
  background: rgba(220, 38, 38, 0.18);
}

.icon-badge.success {
  background: rgba(22, 163, 74, 0.18);
}

.screen-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
}

.screen-sub {
  margin: 0;
  font-size: 14px;
  color: var(--hint);
  line-height: 1.45;
  max-width: 340px;
}

.id-chip {
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  font-size: 13px;
}

.success-summary {
  width: 100%;
  text-align: left;
}

.summary-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.txt-ok {
  color: #4ade80;
  font-weight: 600;
}

.txt-warn {
  color: #fbbf24;
  font-weight: 600;
}

.link-btn {
  margin-top: 6px;
  width: 100%;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.4);
  background: rgba(14, 165, 233, 0.14);
  color: #38bdf8;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.spinner {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
