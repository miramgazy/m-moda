export function formatPrice(value) {
  const num = Number(value || 0)
  return `${Math.round(num).toLocaleString('ru-RU')} ₸`
}

export function formatDateTime(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function extractApiError(error, fallback = 'Произошла ошибка. Попробуйте позже.') {
  if (!error) return fallback
  if (typeof error === 'string') return error
  const data = error.data
  if (data) {
    if (typeof data.detail === 'string') return data.detail
    if (typeof data.message === 'string') return data.message
    const firstKey = Object.keys(data)[0]
    if (firstKey) {
      const val = data[firstKey]
      if (Array.isArray(val) && val.length > 0) return String(val[0])
      if (typeof val === 'string') return val
    }
  }
  return error.message || fallback
}
