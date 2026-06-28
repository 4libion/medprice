import { useEffect, useRef } from 'react'

// Координаты клиник — захардкожены
const CLINICS = [
  {
    name: 'KDL Олимп',
    city: 'Алматы',
    address: 'Несколько адресов',
    phone: '+7 (727) 339-0-339',
    working_hours: 'Пн-Пт 7:00-20:00, Сб 7:00-18:00, Вс 8:00-16:00',
    website: 'https://www.kdlolymp.kz',
    services_count: 94,
    lat: 43.2220,
    lng: 76.8512,
    color: '#0891b2',
  },
  {
    name: 'KDL Олимп Астана',
    city: 'Астана',
    address: 'Несколько адресов',
    phone: '+7 (7172) 57-57-57',
    working_hours: 'Пн-Пт 7:00-20:00, Сб 7:00-18:00, Вс 8:00-16:00',
    website: 'https://www.kdlolymp.kz',
    services_count: 94,
    lat: 51.1694,
    lng: 71.4491,
    color: '#0891b2',
  },
  {
    name: 'Helix',
    city: 'Алматы',
    address: 'ул. Тимирязева 42',
    phone: '+7 (727) 339-5-339',
    working_hours: 'Пн-Пт 7:30-20:00, Сб-Вс 8:00-18:00',
    website: 'https://helix.ru',
    services_count: 11,
    lat: 43.2364,
    lng: 76.9286,
    color: '#16a34a',
  },
  {
    name: 'InVivo',
    city: 'Алматы',
    address: 'ул. Жандосова 60',
    phone: '+7 (727) 313-07-07',
    working_hours: 'Пн-Пт 7:00-20:00, Сб 7:00-18:00',
    website: 'https://invivo.kz',
    services_count: 574,
    lat: 43.2089,
    lng: 76.8894,
    color: '#9333ea',
  },
]

export default function MapPage() {
  const mapRef = useRef(null)
  const mapInstanceRef = useRef(null)

  useEffect(() => {
    if (mapInstanceRef.current) return // уже инициализирована

    // Ждём пока Leaflet загрузится
    const init = () => {
      if (!window.L) { setTimeout(init, 100); return }
      const L = window.L

      const map = L.map(mapRef.current, {
        center: [48.0, 68.0], // центр Казахстана
        zoom: 5,
      })

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap contributors',
        maxZoom: 19,
      }).addTo(map)

      CLINICS.forEach(clinic => {
        const icon = L.divIcon({
          className: '',
          html: `<div style="
            background: ${clinic.color};
            width: 36px; height: 36px;
            border-radius: 50% 50% 50% 0;
            transform: rotate(-45deg);
            border: 3px solid white;
            box-shadow: 0 2px 8px rgba(0,0,0,.3);
          "></div>`,
          iconSize: [36, 36],
          iconAnchor: [18, 36],
          popupAnchor: [0, -36],
        })

        const popup = `
          <div style="font-family: Inter, sans-serif; min-width: 220px;">
            <div style="font-weight: 700; font-size: 1rem; margin-bottom: 6px; color: #0f172a;">
              ${clinic.name}
            </div>
            <div style="font-size: .8rem; color: #475569; margin-bottom: 8px;">
              📍 ${clinic.city}${clinic.address ? ', ' + clinic.address : ''}
            </div>
            ${clinic.phone ? `<div style="font-size: .8rem; color: #475569; margin-bottom: 4px;">📞 ${clinic.phone}</div>` : ''}
            ${clinic.working_hours ? `<div style="font-size: .8rem; color: #475569; margin-bottom: 8px;">🕐 ${clinic.working_hours}</div>` : ''}
            <div style="
              display: inline-block;
              background: #e0f2fe; color: #0891b2;
              padding: 2px 10px; border-radius: 99px;
              font-size: .75rem; font-weight: 600;
              margin-bottom: 8px;
            ">
              ${clinic.services_count} услуг в базе
            </div>
            ${clinic.website ? `
            <div>
              <a href="${clinic.website}" target="_blank" style="
                color: #0891b2; font-size: .8rem; text-decoration: underline;
              ">Сайт клиники →</a>
            </div>` : ''}
          </div>
        `

        L.marker([clinic.lat, clinic.lng], { icon })
          .addTo(map)
          .bindPopup(popup, { maxWidth: 280 })
      })

      mapInstanceRef.current = map
    }

    init()

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove()
        mapInstanceRef.current = null
      }
    }
  }, [])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 60px)' }}>
      {/* Панель с легендой */}
      <div style={{
        background: 'white',
        borderBottom: '1px solid var(--gray-200)',
        padding: '12px 20px',
        display: 'flex',
        gap: 20,
        alignItems: 'center',
        flexWrap: 'wrap',
      }}>
        <span style={{ fontSize: '.85rem', fontWeight: 600, color: 'var(--gray-600)' }}>
          Клиники на карте:
        </span>
        {CLINICS.map(c => (
          <span key={c.name} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '.82rem', color: 'var(--gray-700)' }}>
            <span style={{
              width: 12, height: 12, borderRadius: '50%',
              background: c.color, display: 'inline-block', flexShrink: 0,
            }} />
            {c.name} ({c.city})
          </span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: '.8rem', color: 'var(--gray-400)' }}>
          Кликните на маркер для подробностей
        </span>
      </div>

      {/* Карта */}
      <div ref={mapRef} style={{ flex: 1 }} />
    </div>
  )
}