"""
Выборка тестовых данных для проверки качества нормализации.
Запуск:
    docker exec medprice-backend uv run python -m scripts.test_data
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text

from app.db.session import AsyncSessionLocal


async def main():
    async with AsyncSessionLocal() as s:
        print("=" * 70)
        print("1. ТЕКУЩИЕ ЦЕНЫ ПО ПОПУЛЯРНЫМ УСЛУГАМ (сравнение клиник)")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT sc.name, c.name as clinic, c.city, p.price_kzt
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            JOIN service_catalog sc ON p.catalog_service_id = sc.id
            WHERE p.is_current = true AND c.is_active = true
            AND sc.name IN (
                'Общий анализ крови',
                'Общий анализ мочи',
                'Глюкоза крови',
                'Биохимический анализ крови',
                'ТТГ (тиреотропный гормон)',
                'Витамин D (25-OH)',
                'С-реактивный белок',
                'АЛТ (аланинаминотрансфераза)',
                'Холестерин общий',
                'Коагулограмма'
            )
            ORDER BY sc.name, p.price_kzt
        """)
        )
        current_service = None
        for row in r:
            if row.name != current_service:
                print(f"\n  {row.name}")
                current_service = row.name
            print(f"    {row.clinic:<25} {row.city:<10} {row.price_kzt:>10,.0f} ₸")

        print("\n" + "=" * 70)
        print("2. ПОДОЗРИТЕЛЬНЫЕ ЦЕНЫ (возможные ошибки нормализации)")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT sc.name, c.name as clinic, rs.name_raw, p.price_kzt
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            JOIN service_catalog sc ON p.catalog_service_id = sc.id
            JOIN raw_services rs ON p.raw_service_id = rs.id
            WHERE p.is_current = true AND c.is_active = true
            AND (
                (sc.name ILIKE '%анализ крови%' AND p.price_kzt > 10000) OR
                (sc.name ILIKE '%анализ мочи%' AND p.price_kzt > 5000) OR
                (sc.name ILIKE '%глюкоза%' AND p.price_kzt > 5000) OR
                (sc.name ILIKE '%холестерин%' AND p.price_kzt > 10000) OR
                (sc.name ILIKE '%приём%' AND p.price_kzt > 50000)
            )
            ORDER BY p.price_kzt DESC
            LIMIT 15
        """)
        )
        rows = r.fetchall()
        if rows:
            for row in rows:
                print(f"  ⚠️  {row.price_kzt:>10,.0f} ₸ | {row.name:<30} | {row.clinic}")
                print(f"       raw: {row.name_raw[:70]}")
        else:
            print("  ✅ Подозрительных цен не найдено")

        print("\n" + "=" * 70)
        print("3. СТАТИСТИКА ПО КЛИНИКАМ")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT c.name, c.city, COUNT(p.id) as prices,
                   MIN(p.price_kzt) as min_price,
                   MAX(p.price_kzt) as max_price,
                   AVG(p.price_kzt) as avg_price
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            WHERE p.is_current = true AND c.is_active = true
            GROUP BY c.name, c.city
            ORDER BY prices DESC
        """)
        )
        for row in r:
            print(
                f"  {row.name:<25} {row.city:<10} "
                f"{row.prices:>4} цен | "
                f"мин {row.min_price:>8,.0f} ₸ | "
                f"макс {row.max_price:>10,.0f} ₸ | "
                f"среднее {row.avg_price:>8,.0f} ₸"
            )

        print("\n" + "=" * 70)
        print("4. ТОП-10 САМЫХ ДОРОГИХ УСЛУГ (актуальные цены)")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT sc.name, c.name as clinic, p.price_kzt, rs.name_raw
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            JOIN service_catalog sc ON p.catalog_service_id = sc.id
            JOIN raw_services rs ON p.raw_service_id = rs.id
            WHERE p.is_current = true AND c.is_active = true
            ORDER BY p.price_kzt DESC
            LIMIT 10
        """)
        )
        for i, row in enumerate(r, 1):
            print(f"  {i:2}. {row.price_kzt:>10,.0f} ₸ | {row.name:<35} | {row.clinic}")
            print(f"       raw: {row.name_raw[:70]}")

        print("\n" + "=" * 70)
        print("5. УСЛУГИ С НАИБОЛЬШИМ РАЗБРОСОМ ЦЕН МЕЖДУ КЛИНИКАМИ")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT sc.name,
                   COUNT(DISTINCT p.clinic_id) as clinic_count,
                   MIN(p.price_kzt) as min_price,
                   MAX(p.price_kzt) as max_price,
                   MAX(p.price_kzt) - MIN(p.price_kzt) as diff
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            JOIN service_catalog sc ON p.catalog_service_id = sc.id
            WHERE p.is_current = true AND c.is_active = true
            GROUP BY sc.name
            HAVING COUNT(DISTINCT p.clinic_id) >= 2
            ORDER BY diff DESC
            LIMIT 10
        """)
        )
        for row in r:
            savings = (1 - row.min_price / row.max_price) * 100
            print(f"  {row.name:<40} {row.clinic_count} клиники")
            print(
                f"    мин {row.min_price:>8,.0f} ₸ | макс {row.max_price:>8,.0f} ₸ | "
                f"экономия {savings:.0f}%"
            )

        print("\n" + "=" * 70)
        print("6. СЛУЧАЙНЫЕ 10 МАТЧЕЙ ДЛЯ РУЧНОЙ ПРОВЕРКИ")
        print("=" * 70)
        r = await s.execute(
            text("""
            SELECT sc.name, rs.name_raw, c.name as clinic, p.price_kzt
            FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            JOIN service_catalog sc ON p.catalog_service_id = sc.id
            JOIN raw_services rs ON p.raw_service_id = rs.id
            WHERE p.is_current = true AND c.is_active = true
            ORDER BY RANDOM()
            LIMIT 10
        """)
        )
        for row in r:
            match_ok = (
                "✅"
                if row.name.lower() in row.name_raw.lower()
                or any(w in row.name_raw.lower() for w in row.name.lower().split()[:2])
                else "❓"
            )
            print(f"  {match_ok} [{row.clinic}] {row.price_kzt:>8,.0f} ₸")
            print(f"     canonical: {row.name}")
            print(f"     raw:       {row.name_raw[:70]}")


if __name__ == "__main__":
    asyncio.run(main())
