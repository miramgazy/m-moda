import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'

export const useCatalogStore = defineStore('catalog', () => {
  const categories = ref([])
  const allProducts = ref([])
  const products = ref([])
  const deliveryTariffs = ref([])
  const pickupAddress = ref({
    city: 'Алматы',
    postal_code: '050000',
    address: 'ул. Пушкина 2, магазин Medina_style',
  })
  const storeSettings = ref({
    instagram_url: '',
    tiktok_url: '',
    whatsapp_phone: '',
    whatsapp_url: '',
  })

  const loading = ref(false)
  const error = ref('')

  const filters = ref({
    search: '',
    category: '',
    color: '',
    size: '',
    inStockOnly: false,
  })

  const formattedPickupAddress = computed(() => {
    const parts = []
    if (pickupAddress.value.city) {
      parts.push(`г. ${pickupAddress.value.city}`)
    }
    if (pickupAddress.value.postal_code) {
      parts.push(pickupAddress.value.postal_code)
    }
    if (pickupAddress.value.address) {
      parts.push(pickupAddress.value.address)
    }
    return parts.join(', ')
  })

  const availableColors = computed(() => {
    const set = new Set()
    for (const p of allProducts.value) {
      for (const c of p.available_colors || []) {
        set.add(c)
      }
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'ru'))
  })

  const availableSizes = computed(() => {
    const set = new Set()
    for (const p of allProducts.value) {
      for (const s of p.available_sizes || []) {
        set.add(s)
      }
    }
    return Array.from(set)
  })

  async function fetchCategories() {
    try {
      categories.value = await api.get('/catalog/categories/')
    } catch (err) {
      console.error('Failed to load categories:', err)
    }
  }

  async function fetchStoreSettings() {
    try {
      const data = await api.get('/store/settings/')
      if (data) {
        storeSettings.value = {
          instagram_url: data.instagram_url || '',
          tiktok_url: data.tiktok_url || '',
          whatsapp_phone: data.whatsapp_phone || '',
          whatsapp_url: data.whatsapp_url || '',
        }
        if (data.pickup_city || data.pickup_address) {
          pickupAddress.value = {
            city: data.pickup_city || pickupAddress.value.city,
            postal_code: data.pickup_postal_code ?? '',
            address: data.pickup_address || pickupAddress.value.address,
          }
        }
      }
    } catch (err) {
      console.error('Failed to load store settings:', err)
    }
  }

  async function fetchDeliverySettings() {
    try {
      const data = await api.get('/delivery/settings/')
      deliveryTariffs.value = data.tariffs || []
      if (data.pickup_address) {
        pickupAddress.value = data.pickup_address
      }
    } catch (err) {
      console.error('Failed to load delivery settings:', err)
    }
  }

  async function fetchProducts(withFacets = false) {
    loading.value = true
    error.value = ''
    try {
      const params = new URLSearchParams()
      if (filters.value.search.trim()) params.set('search', filters.value.search.trim())
      if (filters.value.category) params.set('category', filters.value.category)
      if (filters.value.color) params.set('color', filters.value.color)
      if (filters.value.size) params.set('size', filters.value.size)
      if (filters.value.inStockOnly) params.set('in_stock', 'true')

      const qs = params.toString()
      const data = await api.get(`/catalog/products/${qs ? `?${qs}` : ''}`)
      products.value = Array.isArray(data) ? data : []

      if (withFacets || !qs) {
        allProducts.value = products.value
      }
    } catch (err) {
      error.value = err.message || 'Не удалось загрузить каталог товаров.'
    } finally {
      loading.value = false
    }
  }

  async function loadInitialCatalog() {
    await Promise.all([
      fetchCategories(),
      fetchDeliverySettings(),
      fetchProducts(true),
    ])
  }

  function resetFilters() {
    filters.value = {
      search: '',
      category: '',
      color: '',
      size: '',
      inStockOnly: false,
    }
    return fetchProducts()
  }

  return {
    categories,
    allProducts,
    products,
    deliveryTariffs,
    pickupAddress,
    formattedPickupAddress,
    storeSettings,
    loading,
    error,
    filters,
    availableColors,
    availableSizes,
    fetchCategories,
    fetchStoreSettings,
    fetchDeliverySettings,
    fetchProducts,
    loadInitialCatalog,
    resetFilters,
  }
})
