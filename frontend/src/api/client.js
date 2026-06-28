const BASE = '/api/v1'

export async function searchServices({ q, city, category_slug, price_min, price_max, sort, limit = 20, offset = 0 }) {
  const params = new URLSearchParams({ q, sort, limit, offset })
  if (city) params.set('city', city)
  if (category_slug) params.set('category_slug', category_slug)
  if (price_min != null) params.set('price_min', price_min)
  if (price_max != null) params.set('price_max', price_max)
  const res = await fetch(`${BASE}/search/?${params}`)
  if (!res.ok) throw new Error('Search failed')
  return res.json()
}

export async function autocomplete(q) {
  const res = await fetch(`${BASE}/search/autocomplete?q=${encodeURIComponent(q)}&limit=8`)
  if (!res.ok) return []
  return res.json()
}

export async function getPriceHistory(serviceId) {
  const res = await fetch(`${BASE}/prices/history/${serviceId}`)
  if (!res.ok) throw new Error('Not found')
  return res.json()
}

export async function getClinic(clinicId) {
  const res = await fetch(`${BASE}/clinics/${clinicId}`)
  if (!res.ok) throw new Error('Not found')
  return res.json()
}
