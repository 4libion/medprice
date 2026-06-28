"""
Добавляет новые услуги в каталог из unmatched KDL и Helix.
Запуск:
    docker exec medprice-backend uv run python -m scripts.expand_catalog
"""

import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, text

from app.db.session import AsyncSessionLocal
from app.models.service_catalog import ServiceCatalog
from app.models.service_category import ServiceCategory
from app.models.service_synonym import ServiceSynonym
from app.services.normalization_service import NormalizationService
from app.services.price_service import PriceService

# Новые услуги для каталога: (название, category_slug, [синонимы])
NEW_SERVICES = [
    # ── Лаборатория — из KDL Астана ──────────────────────────
    (
        "Альбумин",
        "laboratoriya",
        [
            "Альбумин крови",
            "Albumin",
        ],
    ),
    (
        "Альфа-амилаза",
        "laboratoriya",
        [
            "Альфа-амилаза крови",
            "Амилаза",
            "Amylase",
        ],
    ),
    (
        "Альфа-амилаза панкреатическая",
        "laboratoriya",
        [
            "Альфа-амилаза панкреатическая крови",
            "Панкреатическая амилаза",
        ],
    ),
    (
        "Гамма-глутамилтрансфераза (ГГТП)",
        "laboratoriya",
        [
            "ГГТП",
            "GGT",
            "Гаммаглютамилтрансфераза",
            "Гаммаглютамилтрансфераза (ГГТП) крови",
        ],
    ),
    (
        "Гликозилированный гемоглобин",
        "laboratoriya",
        [
            "HbA1c крови",
            "Гликозилированный гемоглобин крови",
            "Гликированный гемоглобин крови",
        ],
    ),
    (
        "Иммуноглобулин A (IgA)",
        "laboratoriya",
        [
            "IgA",
            "IgA (иммуноглобулин А) крови",
            "Иммуноглобулин А",
        ],
    ),
    (
        "Иммуноглобулин G (IgG)",
        "laboratoriya",
        [
            "IgG",
            "IgG (иммуноглобулин G) крови",
            "Иммуноглобулин G",
        ],
    ),
    (
        "Иммуноглобулин M (IgM)",
        "laboratoriya",
        [
            "IgM",
            "IgM (иммуноглобулин М) крови",
            "Иммуноглобулин М",
        ],
    ),
    (
        "Иммуноглобулин E (IgE)",
        "laboratoriya",
        [
            "IgE",
            "IgЕ (иммуноглобулин Е) крови",
            "IgЕ (иммуноглобулин Е) (динамика) крови",
            "Иммуноглобулин Е общий",
        ],
    ),
    (
        "Аполипопротеин A1",
        "laboratoriya",
        [
            "Аполипопротеин А1",
            "Аполипопротеин А1 крови",
            "ApoA1",
        ],
    ),
    (
        "Аполипопротеин B",
        "laboratoriya",
        [
            "Аполипопротеин В",
            "Аполипопротеин В крови",
            "ApoB",
        ],
    ),
    (
        "Антистрептолизин О (АСЛО)",
        "laboratoriya",
        [
            "АСЛО",
            "ASO",
            "Антистрептолизин О крови",
        ],
    ),
    (
        "Антитела к ЦЦП (АЦЦП)",
        "laboratoriya",
        [
            "АЦЦП",
            "anti-CCP",
            "Антитела к циклическому цитруллинированному пептиду",
            "Антитела к циклическому цитруллинированному пептиду (АЦЦП, anti-CCP, маркер Ревматоидного артрита) крови",
        ],
    ),
    (
        "Витамины D и K",
        "laboratoriya",
        [
            "Витамин D и К (суммарно)",
            "Витамин D, К и йод",
            "Витамины D и К2",
            "Витамины A E D K",
        ],
    ),
    (
        "Аммиак в крови",
        "laboratoriya",
        [
            "Аммиак в плазме крови крови",
            "Аммиак",
            "Ammonia",
        ],
    ),
    (
        "Белковые фракции (электрофорез)",
        "laboratoriya",
        [
            "Белковые фракции (электрофорез белков) крови",
            "Электрофорез белков",
            "Протеинограмма",
        ],
    ),
    (
        "Альфа-1-антитрипсин",
        "laboratoriya",
        [
            "Альфа-1-антитрипсин крови",
            "Alpha-1-antitrypsin",
        ],
    ),
    # ── Лаборатория — из Helix ────────────────────────────────
    (
        "Копрограмма",
        "laboratoriya",
        [
            "Копрограмма",
            "Анализ кала общий",
            "Общий анализ кала",
        ],
    ),
    (
        "Анализ кала на скрытую кровь",
        "laboratoriya",
        [
            "Кал на скрытую кровь",
            "Скрытая кровь в кале",
            "Fecal occult blood",
        ],
    ),
    (
        "Анализ кала на яйца гельминтов",
        "laboratoriya",
        [
            "Кал на яйца глист",
            "Яйца гельминтов",
            "Анализ кала на яйца глистов",
        ],
    ),
    (
        "Анализ кала на цисты простейших",
        "laboratoriya",
        [
            "Цисты простейших",
            "Кал на простейшие",
            "Простейшие в кале",
        ],
    ),
    (
        "Анализ мочи по Нечипоренко",
        "laboratoriya",
        [
            "Моча по Нечипоренко",
            "Нечипоренко",
        ],
    ),
    (
        "Микроскопия секрета простаты",
        "laboratoriya",
        [
            "Микроскопическое исследование секрета предстательной железы (микрофлора)",
            "Секрет простаты микроскопия",
        ],
    ),
    (
        "Микроскопия мазка (3 локализации)",
        "laboratoriya",
        [
            "Микроскопическое исследование отделяемого мочеполовых органов женщин (микрофлора), 3 локализации",
            "Мазок 3 точки",
        ],
    ),
    # ── Процедуры — из Credo Med ──────────────────────────────
    (
        "Внутривенное капельное вливание",
        "protsedura",
        [
            "Внутривенное капельное вливание, длительность процедуры меньше часа (без стоимости лекарств)",
            "Внутривенное капельное вливание, длительность процедуры больше часа (без стоимости лекарств)",
            "Внутривенное капельное вливание (препараты ЦИМ)",
            "Капельница",
            "Капельное вливание в/в",
        ],
    ),
    (
        "Внутримышечная инъекция",
        "protsedura",
        [
            "в/м инъекции (без стоимости препарата)",
            "Внутримышечные инъекции",
            "Инъекция в/м",
        ],
    ),
    (
        "Внутривенная инъекция",
        "protsedura",
        [
            "Внутривенные инъекции без стоимости препарата",
            "Инъекция в/в",
        ],
    ),
    (
        "Перевязка",
        "protsedura",
        [
            "Перевязка раны",
            "Перевязка хирургическая",
        ],
    ),
    (
        "Видеокольпоскопия",
        "diagnostika",
        [
            "Видеокольпоскопия расширенная",
            "Кольпоскопия",
            "Расширенная кольпоскопия",
        ],
    ),
    (
        "УЗИ почек",
        "diagnostika",
        [
            "УЗИ почек и надпочечников",
            "УЗИ почек",
            "Ультразвук почек",
        ],
    ),
    (
        "УЗИ суставов",
        "diagnostika",
        [
            "УЗИ сустава",
            "УЗИ коленного сустава",
            "УЗИ тазобедренного сустава",
        ],
    ),
]


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "-", text.strip())
    return text[:100]


async def main():
    print("=== Расширение каталога услуг ===\n")

    async with AsyncSessionLocal() as session:
        # Загружаем категории
        result = await session.execute(select(ServiceCategory))
        cat_map = {c.slug: c for c in result.scalars().all()}

        added_services = 0
        added_synonyms = 0

        for name, cat_slug, synonyms in NEW_SERVICES:
            slug = slugify(name)

            # Проверяем не существует ли уже
            existing = (
                await session.execute(select(ServiceCatalog).where(ServiceCatalog.slug == slug))
            ).scalar_one_or_none()

            if existing:
                svc = existing
            else:
                if cat_slug not in cat_map:
                    print(f"  ! Категория не найдена: {cat_slug}")
                    continue
                svc = ServiceCatalog(
                    name=name,
                    slug=slug,
                    category_id=cat_map[cat_slug].id,
                    is_active=True,
                )
                session.add(svc)
                await session.flush()
                added_services += 1
                print(f"  + Услуга: {name}")

            # Добавляем синонимы (включая само название)
            all_synonyms = [name] + synonyms
            for syn in all_synonyms:
                syn = syn.strip()
                exists = (
                    await session.execute(
                        select(ServiceSynonym).where(ServiceSynonym.synonym == syn)
                    )
                ).scalar_one_or_none()
                if not exists:
                    session.add(ServiceSynonym(service_id=svc.id, synonym=syn))
                    added_synonyms += 1

        await session.commit()
        print(f"\nДобавлено услуг: {added_services}")
        print(f"Добавлено синонимов: {added_synonyms}")

        # Повторная нормализация всех unmatched
        print("\nЗапускаем повторную нормализацию...")
        norm = NormalizationService(session)
        price_svc = PriceService(session)

        result = await session.execute(
            text("""
            SELECT rs.id, rs.name_raw, rs.price_kzt, ps.clinic_id
            FROM raw_services rs
            JOIN parse_sources ps ON rs.source_id = ps.id
            WHERE rs.catalog_service_id IS NULL AND rs.is_active = true
        """)
        )
        rows = result.fetchall()
        print(f"Ненормализованных: {len(rows)}")

        matched = 0
        for raw_id, name_raw, price_kzt, clinic_id in rows:
            result = await norm.match(raw_id, name_raw)
            if result and price_kzt:
                r2 = await session.execute(
                    text("SELECT catalog_service_id FROM raw_services WHERE id = :id"),
                    {"id": raw_id},
                )
                cat_id = r2.scalar()
                if cat_id:
                    await price_svc.save_price(
                        clinic_id=clinic_id,
                        catalog_service_id=cat_id,
                        raw_service_id=raw_id,
                        price_kzt=price_kzt,
                    )
                    matched += 1

        print(f"Нормализовано дополнительно: {matched}")

        # Итог
        r = await session.execute(text("SELECT COUNT(*) FROM prices WHERE is_current = true"))
        print(f"\nИтого актуальных цен в БД: {r.scalar()}")

        r2 = await session.execute(
            text("""
            SELECT c.name, COUNT(p.id)
            FROM prices p JOIN clinics c ON p.clinic_id = c.id
            WHERE p.is_current = true GROUP BY c.name
        """)
        )
        print("По клиникам:")
        for row in r2:
            print(f"  {row[0]}: {row[1]}")


if __name__ == "__main__":
    asyncio.run(main())
