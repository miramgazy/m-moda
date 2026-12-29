import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

const CART_STORAGE_KEY = 'mmoda_cart_v2'

function loadCart() {
  try {
    const raw = localStorage.getItem(CART_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export const useCartStore = defineStore('cart', () => {
  const items = ref(loadCart())
  const isDrawerOpen = ref(false)
  const isCheckoutOpen = ref(false)
  const toastMessage = ref('')
  let toastTimer = null

  watch(
    items,
    (val) => {
      try {
        localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(val))
      } catch {
        // Ignore storage quota errors
      }
    },
    { deep: true },
  )

  const totalCount = computed(() =>
    items.value.reduce((acc, item) => acc + Number(item.quantity || 0), 0),
  )

  const subtotal = computed(() =>
    items.value.reduce(
      (acc, item) => acc + Number(item.price || 0) * Number(item.quantity || 0),
      0,
    ),
  )

  function showToast(msg) {
    toastMessage.value = msg
    if (toastTimer) clearTimeout(toastTimer)
    toastTimer = setTimeout(() => {
      toastMessage.value = ''
    }, 3200)
  }

  function itemKey(productId, color, size) {
    return `${productId}::${color || ''}::${size || ''}`
  }

  function totalQuantityForProduct(productId, excludeKey = null) {
    return items.value.reduce((sum, item) => {
      if (item.product_id !== productId) return sum
      if (excludeKey && item.key === excludeKey) return sum
      return sum + item.quantity
    }, 0)
  }

  function addItem(product, { quantity = 1, selectedColor = '', selectedSize = '' } = {}) {
    const maxStock = Number(product.stock_quantity ?? 0)
    if (maxStock <= 0) {
      showToast('Товара нет в наличии')
      return false
    }

    const color = selectedColor || (product.available_colors?.[0] ?? '')
    const size = selectedSize || (product.available_sizes?.[0] ?? '')
    const key = itemKey(product.id, color, size)

    const existing = items.value.find((i) => i.key === key)
    const otherVariantsQty = totalQuantityForProduct(product.id, key)
    const availableForThisLine = Math.max(0, maxStock - otherVariantsQty)

    if (availableForThisLine <= 0) {
      showToast(`На складе осталось только ${maxStock} шт. этого товара`)
      return false
    }

    if (existing) {
      const nextQty = Math.min(existing.quantity + quantity, availableForThisLine)
      existing.quantity = nextQty
      existing.stock_quantity = maxStock
      existing.price = Number(product.price)
      existing.image = product.resolved_image_url || existing.image
    } else {
      items.value.push({
        key,
        product_id: product.id,
        article: product.article,
        name: product.name,
        price: Number(product.price),
        image: product.resolved_image_url || '',
        selected_color: color,
        selected_size: size,
        quantity: Math.min(quantity, availableForThisLine),
        stock_quantity: maxStock,
      })
    }

    showToast(`«${product.name}» добавлен в корзину`)
    return true
  }

  function updateQuantity(key, nextQty) {
    const idx = items.value.findIndex((i) => i.key === key)
    if (idx === -1) return

    if (nextQty <= 0) {
      items.value.splice(idx, 1)
      return
    }

    const item = items.value[idx]
    const otherQty = totalQuantityForProduct(item.product_id, key)
    const maxAllowed = Math.max(1, Number(item.stock_quantity || 1) - otherQty)
    item.quantity = Math.min(nextQty, maxAllowed)
  }

  function removeItem(key) {
    items.value = items.value.filter((i) => i.key !== key)
  }

  function clear() {
    items.value = []
  }

  function syncStockFromCatalog(products) {
    if (!Array.isArray(products) || !products.length) return
    const map = new Map(products.map((p) => [p.id, p]))
    items.value = items.value
      .map((item) => {
        const fresh = map.get(item.product_id)
        if (!fresh) return item
        return {
          ...item,
          price: Number(fresh.price),
          stock_quantity: fresh.stock_quantity,
          quantity: fresh.stock_quantity > 0 ? Math.min(item.quantity, fresh.stock_quantity) : 0,
        }
      })
      .filter((item) => item.quantity > 0)
  }

  function openDrawer() {
    isDrawerOpen.value = true
  }

  function closeDrawer() {
    isDrawerOpen.value = false
  }

  function openCheckout() {
    isDrawerOpen.value = false
    isCheckoutOpen.value = true
  }

  function closeCheckout() {
    isCheckoutOpen.value = false
  }

  return {
    items,
    isDrawerOpen,
    isCheckoutOpen,
    toastMessage,
    totalCount,
    subtotal,
    showToast,
    addItem,
    updateQuantity,
    removeItem,
    clear,
    syncStockFromCatalog,
    openDrawer,
    closeDrawer,
    openCheckout,
    closeCheckout,
  }
})
