# MedServicePrice.kz 🏥

**Агрегатор цен на медицинские услуги в Казахстане** — сравнивайте цены на анализы, УЗИ, МРТ и приёмы врачей в клиниках вашего города.

> «Aviasales для медицины» — прозрачные цены без звонков и регистрации.

---

## Что умеет

- 🔍 **Поиск** по названию услуги с автодополнением
- 💰 **Сравнение цен** по клиникам в одном месте
- 📈 **История цен** — график изменения цены по времени
- 🏙️ **Фильтры** по городу, категории, диапазону цен
- 📊 **Сортировка** — дешевле / дороже / свежее

---

## Источники данных

| Клиника | Город | Услуг |
|---------|-------|-------|
| InVivo | Алматы | 574 |
| KDL Олимп | Алматы | 94 |
| KDL Олимп | Астана | 94 |
| Helix | Алматы | 11 |

**Итого: 773 актуальные цены** по 2 городам

---

## Стек

**Backend:** Python 3.12 · FastAPI · SQLAlchemy 2.0 Async · PostgreSQL 17 · Alembic · httpx · BeautifulSoup4 · uv

**Frontend:** React 18 · Vite · Recharts

**Инфраструктура:** Docker · Docker Compose

---

## Быстрый старт

### Требования
- Docker 20+
- Node.js 18+

### 1. Клонировать репозиторий

```bash
git clone https://github.com/YOUR_USERNAME/medprice.git
cd medprice
```

### 2. Поднять инфраструктуру

```bash
docker compose up -d
```

PostgreSQL + FastAPI backend поднимутся автоматически.
API доступно на `http://localhost:8000/docs`

### 3. Заполнить базу данных

```bash
docker exec medprice-backend uv run python -m scripts.seed
```

Парсинг 4 клиник занимает ~3-5 минут. После завершения в БД будет 700+ цен.

### 4. Запустить фронтенд

```bash
cd frontend
npm install
npm run dev
```

Открыть `http://localhost:3000`

---

## Архитектура

```
Парсеры (KDL / Helix / InVivo)
    ↓
RawService — сырые данные «как есть»
    ↓
NormalizationService — матчинг по синонимам (~200+)
    ↓
Price — история цен (is_current флаг)
    ↓
API /api/v1/search/ → React Frontend
```

### Нормализация названий

Клиники называют одну и ту же услугу по-разному:
- KDL: `«Клинический анализ крови с лейкоцитарной формулой и СОЭ»`
- Helix: `«Общий анализ крови (ОАК)»`
- InVivo: `«Анализ крови клинический развернутый»`

Все три матчатся к единому каталогу → `«Общий анализ крови»` и становятся сравнимыми.

Стратегии матчинга (по порядку):
1. Точное совпадение по синониму (case-insensitive)
2. Синоним входит в название как подстрока (берём самый длинный)

### История цен

При каждом новом парсинге старая запись цены помечается `is_current=False`, создаётся новая `is_current=True`. История не удаляется — это позволяет строить график изменения цен.

---

## API

```
GET /api/v1/search/?q=анализ крови&city=Алматы
GET /api/v1/search/autocomplete?q=ана
GET /api/v1/clinics/{clinic_id}
GET /api/v1/prices/history/{service_id}
GET /health
```

Swagger UI: `http://localhost:8000/docs`

---

## Структура проекта

```
medprice/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # search, clinics, prices
│   │   ├── models/          # 8 таблиц
│   │   ├── repositories/    # слой данных
│   │   ├── services/        # нормализация, парсинг, цены
│   │   └── parsers/         # kdl, helix, invivo
│   ├── scripts/
│   │   └── seed.py          # инициализация БД + парсинг
│   └── migrations/          # Alembic
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── api/client.js
│       └── components/PriceHistoryModal.jsx
└── docker-compose.yml
```

---

## Дорожная карта

- [ ] Celery Beat — автоматический парсинг по расписанию
- [ ] Новые клиники — Credo Med, Олимп клиника
- [ ] Карта клиник
- [ ] Уведомления о снижении цены
- [ ] Мобильное приложение

---

Разработано на хакатоне **Кейс 1 MedPrice**, июнь 2026.
