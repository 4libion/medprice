import { useState, useEffect, useRef, useCallback } from 'react'
import { Routes, Route, Link, useLocation } from 'react-router-dom'
import { searchServices, autocomplete } from './api/client'
import PriceHistoryModal from './components/PriceHistoryModal'
import MapPage from './pages/MapPage'

const CITIES = ['', 'Алматы', 'Астана', 'Шымкент', 'Атырау']
const CATEGORIES = [
  { slug: '', label: 'Все категории' },
  { slug: 'laboratoriya', label: 'Лаборатория' },
  { slug: 'diagnostika', label: 'Диагностика' },
  { slug: 'priyom-vracha', label: 'Приём врача' },
  { slug: 'protsedura', label: 'Процедура' },
]

// Координаты клиник для сортировки по расстоянию
const CLINIC_COORDS = {
  'KDL Олимп':        { lat: 43.2220, lng: 76.8512 },
  'KDL Олимп Астана': { lat: 51.1694, lng: 71.4491 },
  'Helix':            { lat: 43.2364, lng: 76.9286 },
  'InVivo':           { lat: 43.2089, lng: 76.8894 },
}

function haversine(lat1, lng1, lat2, lng2) {
  const R = 6371
  const dLat = (lat2 - lat1) * Math.PI / 180
  const dLng = (lng2 - lng1) * Math.PI / 180
  const a = Math.sin(dLat/2)**2 +
    Math.cos(lat1 * Math.PI/180) * Math.cos(lat2 * Math.PI/180) * Math.sin(dLng/2)**2
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a))
}

function formatPrice(v) {
  return new Intl.NumberFormat('ru-KZ').format(Math.round(v)) + ' ₸'
}

function categoryTag(cat) {
  if (!cat) return null
  const lower = cat.toLowerCase()
  let cls = 'tag'
  if (lower.includes('лаборат') || lower.includes('анализ')) cls += ' lab'
  else if (lower.includes('диагност') || lower.includes('узи') || lower.includes('мрт')) cls += ' diag'
  else if (lower.includes('врач') || lower.includes('приём') || lower.includes('прием')) cls += ' doctor'
  return <span className={cls}>{cat}</span>
}

const PAGE_SIZE = 20

function SearchPage() {
  const [query, setQuery] = useState('')
  const [inputVal, setInputVal] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [showSugg, setShowSugg] = useState(false)

  const [city, setCity] = useState('')
  const [categorySlug, setCategorySlug] = useState('')
  const [priceMin, setPriceMin] = useState('')
  const [priceMax, setPriceMax] = useState('')
  const [sort, setSort] = useState('price_asc')
  const [page, setPage] = useState(0)

  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)

  const [historyService, setHistoryService] = useState(null)

  // Геолокация
  const [userCoords, setUserCoords] = useState(null)
  const [geoLoading, setGeoLoading] = useState(false)
  const [geoError, setGeoError] = useState(null)

  const inputRef = useRef()
  const acTimer = useRef()

  // Запрашиваем геолокацию когда выбран sort=nearest
  useEffect(() => {
    if (sort !== 'nearest') return
    if (userCoords) return // уже есть

    setGeoLoading(true)
    setGeoError(null)

    navigator.geolocation.getCurrentPosition(
      pos => {
        setUserCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude })
        setGeoLoading(false)
      },
      err => {
        setGeoError('Не удалось получить геолокацию. Разрешите доступ в браузере.')
        setGeoLoading(false)
        setSort('price_asc') // откат
      },
      { timeout: 8000 }
    )
  }, [sort])

  // Сортировка по расстоянию — на фронте
  const sortedResults = useCallback((rows) => {
    if (sort !== 'nearest' || !userCoords || !rows) return rows
    return [...rows].sort((a, b) => {
      const ca = CLINIC_COORDS[a.clinic_name]
      const cb = CLINIC_COORDS[b.clinic_name]
      const da = ca ? haversine(userCoords.lat, userCoords.lng, ca.lat, ca.lng) : 9999
      const db = cb ? haversine(userCoords.lat, userCoords.lng, cb.lat, cb.lng) : 9999
      return da - db
    })
  }, [sort, userCoords])

  useEffect(() => {
    clearTimeout(acTimer.current)
    if (inputVal.length < 2) { setSuggestions([]); return }
    acTimer.current = setTimeout(async () => {
      const res = await autocomplete(inputVal)
      setSuggestions(res)
      setShowSugg(true)
    }, 200)
  }, [inputVal])

  const doSearch = useCallback(async (q, p = 0) => {
    if (!q?.trim()) return
    setLoading(true)
    setSearched(true)
    setShowSugg(false)
    try {
      const apiSort = sort === 'nearest' ? 'price_asc' : sort
      const data = await searchServices({
        q,
        city: city || undefined,
        category_slug: categorySlug || undefined,
        price_min: priceMin ? Number(priceMin) : undefined,
        price_max: priceMax ? Number(priceMax) : undefined,
        sort: apiSort,
        limit: sort === 'nearest' ? 100 : PAGE_SIZE, // берём больше для сортировки
        offset: sort === 'nearest' ? 0 : p * PAGE_SIZE,
      })
      setResults(data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [city, categorySlug, priceMin, priceMax, sort])

  useEffect(() => {
    if (searched && query) { setPage(0); doSearch(query, 0) }
  }, [city, categorySlug, sort])

  // Ждём геолокацию перед поиском nearest
  useEffect(() => {
    if (sort === 'nearest' && userCoords && searched && query) {
      doSearch(query, 0)
    }
  }, [userCoords])

  function handleSubmit(e) {
    e?.preventDefault()
    const q = inputVal.trim()
    if (!q) return
    setQuery(q); setPage(0); doSearch(q, 0)
  }

  function handleSuggClick(s) {
    setInputVal(s.name); setQuery(s.name)
    setShowSugg(false)
    doSearch(s.name, 0)
  }

  function handlePageChange(p) {
    setPage(p); doSearch(query, p)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const displayResults = sort === 'nearest'
    ? sortedResults(results?.results || [])
    : results?.results || []

  const totalPages = (sort === 'nearest')
    ? 1
    : results ? Math.ceil(results.total / PAGE_SIZE) : 0

  return (
    <>
      <section className="hero">
        <div className="container">
          <h1>Сравни цены на медуслуги</h1>
          <p>Анализы, УЗИ, МРТ, приёмы врачей — найди дешевле за секунды</p>

          <form className="search-wrap" onSubmit={handleSubmit}>
            <input
              ref={inputRef}
              className="search-input"
              placeholder="Например: общий анализ крови, УЗИ щитовидной..."
              value={inputVal}
              onChange={e => setInputVal(e.target.value)}
              onFocus={() => suggestions.length && setShowSugg(true)}
              onBlur={() => setTimeout(() => setShowSugg(false), 150)}
              autoComplete="off"
            />
            <button className="search-btn" type="submit">Найти</button>

            {showSugg && suggestions.length > 0 && (
              <div className="autocomplete">
                {suggestions.map(s => (
                  <div key={s.id} className="autocomplete-item" onMouseDown={() => handleSuggClick(s)}>
                    <span style={{ flex: 1 }}>{s.name}</span>
                    <span className="autocomplete-cat">{s.category}</span>
                  </div>
                ))}
              </div>
            )}
          </form>

          <div className="hero-stats">
            <div className="hero-stat"><strong>4</strong> клиники</div>
            <div className="hero-stat"><strong>2</strong> города</div>
            <div className="hero-stat"><strong>773</strong> цены</div>
          </div>
        </div>
      </section>

      {searched && (
        <div className="filters">
          <div className="container filters-inner">
            <span className="filter-label">Фильтры:</span>
            <select className="filter-select" value={city} onChange={e => setCity(e.target.value)}>
              <option value="">Все города</option>
              {CITIES.filter(Boolean).map(c => <option key={c} value={c}>{c}</option>)}
            </select>
            <select className="filter-select" value={categorySlug} onChange={e => setCategorySlug(e.target.value)}>
              {CATEGORIES.map(c => <option key={c.slug} value={c.slug}>{c.label}</option>)}
            </select>
            <input
              className="filter-input" type="number" placeholder="Цена от ₸"
              value={priceMin} onChange={e => setPriceMin(e.target.value)}
              style={{ width: 110 }}
              onBlur={() => searched && query && doSearch(query, 0)}
            />
            <input
              className="filter-input" type="number" placeholder="до ₸"
              value={priceMax} onChange={e => setPriceMax(e.target.value)}
              style={{ width: 110 }}
              onBlur={() => searched && query && doSearch(query, 0)}
            />
            <select className="filter-select" value={sort} onChange={e => setSort(e.target.value)}>
              <option value="price_asc">Дешевле сначала</option>
              <option value="price_desc">Дороже сначала</option>
              <option value="updated_desc">Свежее сначала</option>
              <option value="nearest">📍 Ближайший</option>
            </select>

            {/* Статус геолокации */}
            {sort === 'nearest' && geoLoading && (
              <span style={{ fontSize: '.8rem', color: 'var(--teal)', display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ width: 12, height: 12, border: '2px solid var(--teal)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin .7s linear infinite', display: 'inline-block' }} />
                Определяем местоположение...
              </span>
            )}
            {sort === 'nearest' && userCoords && !geoLoading && (
              <span style={{ fontSize: '.8rem', color: 'var(--green)' }}>
                ✓ Местоположение определено
              </span>
            )}
            {geoError && (
              <span style={{ fontSize: '.8rem', color: 'var(--red)' }}>{geoError}</span>
            )}
          </div>
        </div>
      )}

      <main className="results-section">
        <div className="container">
          {loading && <div className="spinner" />}

          {!loading && results && (
            <>
              <div className="results-header">
                <p className="results-count">
                  {displayResults.length === 0
                    ? 'Ничего не найдено'
                    : `Найдено ${results.total} результат${results.total === 1 ? '' : results.total < 5 ? 'а' : 'ов'}`}
                </p>
                {displayResults.length > 0 && sort !== 'nearest' && (
                  <span style={{ fontSize: '.8rem', color: 'var(--gray-400)' }}>
                    Страница {page + 1} из {totalPages}
                  </span>
                )}
              </div>

              {displayResults.length === 0 && (
                <div className="empty">
                  <h3>По запросу «{query}» ничего не найдено</h3>
                  <p>Попробуйте другое название или проверьте написание</p>
                </div>
              )}

              <div className="results-grid">
                {displayResults.map((r, i) => {
                  // Расстояние до клиники
                  const coords = CLINIC_COORDS[r.clinic_name]
                  const dist = (sort === 'nearest' && userCoords && coords)
                    ? haversine(userCoords.lat, userCoords.lng, coords.lat, coords.lng)
                    : null

                  return (
                    <div key={i} className="card">
                      <div>
                        <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
                          <span className="card-service">{r.service_name}</span>
                          {categoryTag(r.category)}
                          {dist !== null && (
                            <span style={{
                              fontSize: '.72rem', fontWeight: 600,
                              padding: '2px 8px', borderRadius: 99,
                              background: '#fef9c3', color: '#854d0e',
                            }}>
                              📍 {dist < 1 ? `${Math.round(dist*1000)} м` : `${dist.toFixed(1)} км`}
                            </span>
                          )}
                        </div>
                        <div className="card-clinic">{r.clinic_name}</div>
                        <div className="card-meta">
                          {r.city && <span>📍 {r.city}{r.address ? `, ${r.address}` : ''}</span>}
                          {r.phone && <span>📞 {r.phone}</span>}
                          {r.working_hours && <span>🕐 {r.working_hours}</span>}
                        </div>
                      </div>
                      <div className="card-price">
                        {formatPrice(r.price_kzt)}
                        <small>Обновлено {new Date(r.parsed_at).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })}</small>
                      </div>
                      <button
                        className="card-history-btn"
                        onClick={() => setHistoryService({ id: r.service_id, name: r.service_name })}
                      >
                        История цен →
                      </button>
                    </div>
                  )
                })}
              </div>

              {totalPages > 1 && sort !== 'nearest' && (
                <div className="pagination">
                  <button className="page-btn" disabled={page === 0} onClick={() => handlePageChange(page - 1)}>←</button>
                  {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => {
                    const p = totalPages <= 7 ? i : page <= 3 ? i : page >= totalPages - 4 ? totalPages - 7 + i : page - 3 + i
                    return (
                      <button key={p} className={`page-btn${p === page ? ' active' : ''}`} onClick={() => handlePageChange(p)}>
                        {p + 1}
                      </button>
                    )
                  })}
                  <button className="page-btn" disabled={page >= totalPages - 1} onClick={() => handlePageChange(page + 1)}>→</button>
                </div>
              )}
            </>
          )}

          {!loading && !searched && (
            <div className="empty" style={{ paddingTop: 60 }}>
              <h3>Введите название услуги для поиска</h3>
              <p>Например: «анализ крови», «УЗИ брюшной полости», «терапевт»</p>
            </div>
          )}
        </div>
      </main>

      {historyService && (
        <PriceHistoryModal
          serviceId={historyService.id}
          serviceName={historyService.name}
          onClose={() => setHistoryService(null)}
        />
      )}
    </>
  )
}

function Header() {
  const location = useLocation()
  return (
    <header className="header">
      <div className="container header-inner">
        <Link to="/" className="logo">Med<span>Price</span>.kz</Link>
        <nav style={{ display: 'flex', gap: 4 }}>
          <Link to="/" style={{
            padding: '6px 14px', borderRadius: 8, fontSize: '.875rem', fontWeight: 500,
            background: location.pathname === '/' ? 'var(--teal-light)' : 'transparent',
            color: location.pathname === '/' ? 'var(--teal)' : 'var(--gray-600)',
          }}>🔍 Поиск</Link>
          <Link to="/map" style={{
            padding: '6px 14px', borderRadius: 8, fontSize: '.875rem', fontWeight: 500,
            background: location.pathname === '/map' ? 'var(--teal-light)' : 'transparent',
            color: location.pathname === '/map' ? 'var(--teal)' : 'var(--gray-600)',
          }}>🗺️ Карта клиник</Link>
        </nav>
      </div>
    </header>
  )
}

export default function App() {
  return (
    <>
      <Header />
      <Routes>
        <Route path="/" element={<SearchPage />} />
        <Route path="/map" element={<MapPage />} />
      </Routes>
    </>
  )
}