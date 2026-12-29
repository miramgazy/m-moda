const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

export const STORAGE_KEYS = {
  CUSTOMER_ACCESS: 'mmoda_customer_access',
  CUSTOMER_REFRESH: 'mmoda_customer_refresh',
  ADMIN_ACCESS: 'mmoda_admin_access',
  ADMIN_REFRESH: 'mmoda_admin_refresh',
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

let refreshPromise = null

async function refreshCustomerAccessToken() {
  const refresh = localStorage.getItem(STORAGE_KEYS.CUSTOMER_REFRESH)
  if (!refresh) return null

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/token/refresh/`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh }),
        })
        if (!res.ok) {
          localStorage.removeItem(STORAGE_KEYS.CUSTOMER_ACCESS)
          localStorage.removeItem(STORAGE_KEYS.CUSTOMER_REFRESH)
          return null
        }
        const data = await res.json()
        if (data.access) {
          localStorage.setItem(STORAGE_KEYS.CUSTOMER_ACCESS, data.access)
          if (data.refresh) {
            localStorage.setItem(STORAGE_KEYS.CUSTOMER_REFRESH, data.refresh)
          }
          return data.access
        }
        return null
      } catch {
        return null
      } finally {
        refreshPromise = null
      }
    })()
  }

  return refreshPromise
}

async function rawRequest(path, options = {}, authMode = 'customer', retryOn401 = true) {
  const url = path.startsWith('http')
    ? path
    : `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`

  const headers = {
    Accept: 'application/json',
    ...(options.headers || {}),
  }

  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }

  if (authMode === 'customer') {
    const token = localStorage.getItem(STORAGE_KEYS.CUSTOMER_ACCESS)
    if (token) headers.Authorization = `Bearer ${token}`
  } else if (authMode === 'admin') {
    const token = localStorage.getItem(STORAGE_KEYS.ADMIN_ACCESS)
    if (token) headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(url, {
    ...options,
    headers,
    body:
      options.body && typeof options.body === 'object' && !(options.body instanceof FormData)
        ? JSON.stringify(options.body)
        : options.body,
  })

  if (response.status === 401 && retryOn401 && authMode === 'customer') {
    const newAccess = await refreshCustomerAccessToken()
    if (newAccess) {
      return rawRequest(path, options, authMode, false)
    }
  }

  let data = null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    try {
      data = await response.json()
    } catch {
      data = null
    }
  }

  if (!response.ok) {
    const message =
      (data && (data.detail || data.message)) ||
      `Ошибка запроса (HTTP ${response.status})`
    throw new ApiError(message, response.status, data)
  }

  return data
}

export const api = {
  get: (path, options = {}) => rawRequest(path, { ...options, method: 'GET' }, 'customer'),
  post: (path, body, options = {}) =>
    rawRequest(path, { ...options, method: 'POST', body }, 'customer'),
  put: (path, body, options = {}) =>
    rawRequest(path, { ...options, method: 'PUT', body }, 'customer'),
  delete: (path, options = {}) => rawRequest(path, { ...options, method: 'DELETE' }, 'customer'),
}

export const adminApi = {
  get: (path, options = {}) => rawRequest(path, { ...options, method: 'GET' }, 'admin', false),
  post: (path, body, options = {}) =>
    rawRequest(path, { ...options, method: 'POST', body }, 'admin', false),
  put: (path, body, options = {}) =>
    rawRequest(path, { ...options, method: 'PUT', body }, 'admin', false),
  patch: (path, body, options = {}) =>
    rawRequest(path, { ...options, method: 'PATCH', body }, 'admin', false),
  delete: (path, options = {}) => rawRequest(path, { ...options, method: 'DELETE' }, 'admin', false),
}
