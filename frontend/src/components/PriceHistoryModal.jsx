import { useState, useEffect } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { getPriceHistory } from '../api/client'

function formatPrice(v) {
  return new Intl.NumberFormat('ru-KZ').format(v) + ' ₸'
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
}

const COLORS = ['#0891b2','#16a34a','#d97706','#9333ea','#e11d48','#0ea5e9']

export default function PriceHistoryModal({ serviceId, serviceName, onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getPriceHistory(serviceId)
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [serviceId])

  // Build chart data: group by date, columns per clinic
  const chartData = (() => {
    if (!data?.history?.length) return []
    const byDate = {}
    const clinics = new Set()
    data.history.forEach(r => {
      const date = formatDate(r.parsed_at)
      if (!byDate[date]) byDate[date] = { date }
      byDate[date][r.clinic_name] = r.price_kzt
      clinics.add(r.clinic_name)
    })
    return { rows: Object.values(byDate).reverse(), clinics: [...clinics] }
  })()

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal">
        <div className="modal-header">
          <div>
            <div style={{ fontSize: '.8rem', color: 'var(--teal)', fontWeight: 600, marginBottom: 4 }}>
              История цен
            </div>
            <div className="modal-title">{serviceName}</div>
          </div>
          <button className="modal-close" onClick={onClose}>×</button>
        </div>

        {loading && <div className="spinner" />}

        {!loading && data && chartData.rows?.length > 0 && (
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={chartData.rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} />
              <YAxis tickFormatter={v => (v/1000).toFixed(0) + 'к'} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v) => formatPrice(v)} />
              <Legend />
              {chartData.clinics.map((clinic, i) => (
                <Line
                  key={clinic} type="monotone" dataKey={clinic}
                  stroke={COLORS[i % COLORS.length]} strokeWidth={2}
                  dot={{ r: 4 }} connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}

        {!loading && data && (
          <div style={{ marginTop: 24 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '.875rem' }}>
              <thead>
                <tr style={{ borderBottom: '2px solid var(--gray-200)' }}>
                  <th style={{ textAlign: 'left', padding: '8px 0', color: 'var(--gray-600)' }}>Клиника</th>
                  <th style={{ textAlign: 'left', padding: '8px 0', color: 'var(--gray-600)' }}>Город</th>
                  <th style={{ textAlign: 'right', padding: '8px 0', color: 'var(--gray-600)' }}>Цена</th>
                  <th style={{ textAlign: 'right', padding: '8px 0', color: 'var(--gray-600)' }}>Дата</th>
                </tr>
              </thead>
              <tbody>
                {data.history.filter(r => r.is_current).map((r, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--gray-100)' }}>
                    <td style={{ padding: '10px 0', fontWeight: 600 }}>{r.clinic_name}</td>
                    <td style={{ padding: '10px 0', color: 'var(--gray-600)' }}>{r.city}</td>
                    <td style={{ padding: '10px 0', textAlign: 'right', fontFamily: 'Manrope', fontWeight: 700, color: 'var(--teal-dark)' }}>
                      {formatPrice(r.price_kzt)}
                    </td>
                    <td style={{ padding: '10px 0', textAlign: 'right', color: 'var(--gray-400)', fontSize: '.8rem' }}>
                      {formatDate(r.parsed_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!loading && (!data?.history?.length) && (
          <div className="empty">
            <h3>Истории цен пока нет</h3>
            <p>Данные появятся после следующего парсинга</p>
          </div>
        )}
      </div>
    </div>
  )
}
