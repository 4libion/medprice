"""
Seed script: заполняет БД начальными данными и запускает парсеры.

Запуск:
    cd ~/Desktop/medprice/backend
    uv run python -m scripts.seed
"""

import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.clinic import Clinic
from app.models.parse_source import ParseSource
from app.models.service_catalog import ServiceCatalog
from app.models.service_category import ServiceCategory
from app.models.service_synonym import ServiceSynonym
from app.parsers.credomedclinic import CredoMedParser
from app.parsers.helix import HelixParser
from app.parsers.invivo import InVivoParser
from app.parsers.kdl import CITY_URLS, KDLParser
from app.services.parser_service import ParserService

# ──────────────────────────────────────────────
# 1. Справочник категорий
# ──────────────────────────────────────────────
CATEGORIES = [
    {
        "name": "Лаборатория",
        "slug": "laboratoriya",
        "description": "Анализы крови, мочи, биохимия и др.",
    },
    {"name": "Диагностика", "slug": "diagnostika", "description": "УЗИ, МРТ, КТ, рентген, ЭКГ"},
    {"name": "Приём врача", "slug": "priyom-vracha", "description": "Консультации специалистов"},
    {
        "name": "Процедура",
        "slug": "protsedura",
        "description": "Медицинские манипуляции и процедуры",
    },
    {"name": "Другое", "slug": "drugoe", "description": "Прочие медицинские услуги"},
    {"name": "Стоматология", "slug": "stomatologiya", "description": "Стоматологические услуги"},
]

# ──────────────────────────────────────────────
# 2. Нормализованный справочник услуг + синонимы
# ──────────────────────────────────────────────
# Формат: (canonical_name, category_slug, [synonyms])
SERVICE_CATALOG = [
    # Лаборатория — самые частые запросы
    (
        "Общий анализ крови",
        "laboratoriya",
        [
            "ОАК",
            "CBC",
            "Клинический анализ крови",
            "Анализ крови общий",
            "Общий анализ крови (ОАК)",
            "Клинический анализ крови (ОАК)",
            "Кровь общий",
        ],
    ),
    (
        "Общий анализ мочи",
        "laboratoriya",
        [
            "ОАМ",
            "Анализ мочи общий",
            "Мочa общая",
            "Урина общая",
        ],
    ),
    (
        "Биохимический анализ крови",
        "laboratoriya",
        [
            "Биохимия крови",
            "Биохимия",
            "Биохимический анализ",
            "Кровь биохимия",
        ],
    ),
    (
        "Глюкоза крови",
        "laboratoriya",
        [
            "Сахар крови",
            "Glucose",
            "Глюкоза",
            "Сахар в крови",
            "Кровь на сахар",
        ],
    ),
    (
        "Холестерин общий",
        "laboratoriya",
        [
            "Холестерол общий",
            "Cholesterol",
            "Холестерин",
        ],
    ),
    (
        "ТТГ (тиреотропный гормон)",
        "laboratoriya",
        [
            "ТТГ",
            "TSH",
            "Тиреотропный гормон",
            "Гормон щитовидной железы ТТГ",
        ],
    ),
    (
        "Т4 свободный",
        "laboratoriya",
        [
            "Т4 св",
            "FT4",
            "Свободный тироксин",
            "Тироксин свободный",
        ],
    ),
    (
        "ПСА общий",
        "laboratoriya",
        [
            "PSA",
            "Простатспецифический антиген",
            "ПСА",
            "Простатический специфический антиген",
        ],
    ),
    (
        "HbA1c (гликированный гемоглобин)",
        "laboratoriya",
        [
            "HbA1c",
            "Гликированный гемоглобин",
            "Гликогемоглобин",
            "HBA1C",
        ],
    ),
    (
        "Коагулограмма",
        "laboratoriya",
        [
            "Коагулограмма базовая",
            "МНО",
            "ПТВ",
            "АЧТВ",
            "Свертываемость крови",
        ],
    ),
    (
        "С-реактивный белок",
        "laboratoriya",
        [
            "СРБ",
            "CRP",
            "С-реактивный протеин",
            "C-reactive protein",
        ],
    ),
    ("Ферритин", "laboratoriya", ["Ferritin", "Железо запасное"]),
    ("Железо сывороточное", "laboratoriya", ["Железо", "Fe", "Сывороточное железо"]),
    (
        "Витамин D (25-OH)",
        "laboratoriya",
        [
            "25-OH витамин D",
            "Витамин Д",
            "25(OH)D",
            "Кальцидиол",
        ],
    ),
    ("Витамин B12", "laboratoriya", ["Цианокобаламин", "Кобаламин", "B12"]),
    ("Фолиевая кислота", "laboratoriya", ["Фолат", "Vitamin B9", "B9"]),
    (
        "ВИЧ (антитела)",
        "laboratoriya",
        [
            "ВИЧ",
            "HIV",
            "Антитела к ВИЧ 1/2",
            "Anti-HIV",
        ],
    ),
    (
        "Гепатит B (HBsAg)",
        "laboratoriya",
        [
            "HBsAg",
            "Гепатит В поверхностный антиген",
            "Гепатит Б",
        ],
    ),
    (
        "Гепатит C (антитела)",
        "laboratoriya",
        [
            "Anti-HCV",
            "Гепатит С антитела",
            "Антитела к гепатиту С",
        ],
    ),
    (
        "Мазок на флору",
        "laboratoriya",
        [
            "Мазок флора",
            "Флора мазок",
            "Гинекологический мазок",
            "Бактериоскопия мазка",
            "Микроскопия мазка",
        ],
    ),
    (
        "ПЦР на COVID-19",
        "laboratoriya",
        [
            "COVID PCR",
            "ПЦР COVID",
            "ПЦР коронавирус",
            "SARS-CoV-2 ПЦР",
        ],
    ),
    (
        "Группа крови и резус-фактор",
        "laboratoriya",
        [
            "Группа крови",
            "Резус фактор",
            "Группа крови + резус",
            "Группа крови и резус",
            "AB0 резус",
        ],
    ),
    ("Креатинин", "laboratoriya", ["Creatinine", "Кретинин", "Creatinin"]),
    ("Мочевина", "laboratoriya", ["Urea", "BUN", "Мочевина крови"]),
    (
        "АЛТ (аланинаминотрансфераза)",
        "laboratoriya",
        [
            "АЛТ",
            "ALT",
            "Аланинаминотрансфераза",
            "АЛАТ",
        ],
    ),
    (
        "АСТ (аспартатаминотрансфераза)",
        "laboratoriya",
        [
            "АСТ",
            "AST",
            "Аспартатаминотрансфераза",
            "АСАТ",
        ],
    ),
    (
        "Билирубин общий",
        "laboratoriya",
        [
            "Билирубин",
            "Bilirubin total",
            "Билирубин общий сыворотки",
        ],
    ),
    (
        "Общий белок",
        "laboratoriya",
        [
            "Белок общий",
            "Total protein",
            "Протеин общий",
        ],
    ),
    ("Кальций", "laboratoriya", ["Ca", "Calcium", "Кальций сывороточный"]),
    ("Калий", "laboratoriya", ["K", "Potassium", "Калий сывороточный"]),
    ("Натрий", "laboratoriya", ["Na", "Sodium", "Натрий сывороточный"]),
    (
        "Тестостерон общий",
        "laboratoriya",
        [
            "Тестостерон",
            "Testosterone",
            "Тестостерон общий сывороточный",
        ],
    ),
    ("Прогестерон", "laboratoriya", ["Progesterone", "Прогестерон сывороточный"]),
    ("Эстрадиол", "laboratoriya", ["E2", "Estradiol", "Эстроген"]),
    ("Пролактин", "laboratoriya", ["Prolactin", "Пролактин сывороточный"]),
    ("ФСГ", "laboratoriya", ["FSH", "Фолликулостимулирующий гормон"]),
    ("ЛГ", "laboratoriya", ["LH", "Лютеинизирующий гормон"]),
    ("Инсулин", "laboratoriya", ["Insulin", "Инсулин сывороточный"]),
    (
        "ИФА на описторхоз",
        "laboratoriya",
        [
            "Описторхоз",
            "Антитела к описторхозу",
            "Opisthorchis",
        ],
    ),
    (
        "Антитела к токсоплазме IgG",
        "laboratoriya",
        [
            "Токсоплазма IgG",
            "Toxoplasma IgG",
            "Антитела к токсоплазме",
        ],
    ),
    (
        "Скорость оседания эритроцитов",
        "laboratoriya",
        [
            "СОЭ",
            "ESR",
            "РОЭ",
            "Скорость оседания эритроцитов",
        ],
    ),
    ("Тромбоциты", "laboratoriya", ["PLT", "Platelets", "Тромбоциты крови"]),
    # Диагностика
    (
        "УЗИ брюшной полости",
        "diagnostika",
        [
            "УЗИ живота",
            "УЗИ органов брюшной полости",
            "УЗИ брюшная полость",
            "УЗ исследование брюшной полости",
        ],
    ),
    (
        "УЗИ щитовидной железы",
        "diagnostika",
        [
            "УЗИ щитовидки",
            "УЗ щитовидная железа",
            "УЗИ ЩЖ",
        ],
    ),
    (
        "УЗИ малого таза",
        "diagnostika",
        [
            "УЗИ органов малого таза",
            "УЗИ ОМТ",
            "УЗИ матки и яичников",
        ],
    ),
    (
        "УЗИ молочных желез",
        "diagnostika",
        [
            "УЗИ груди",
            "УЗИ молочных желёз",
            "УЗИ МЖ",
            "Ультразвук молочных желез",
        ],
    ),
    (
        "ЭКГ",
        "diagnostika",
        [
            "Электрокардиограмма",
            "Кардиограмма",
            "ЭКГ покоя",
            "ECG",
            "EKG",
        ],
    ),
    (
        "МРТ головного мозга",
        "diagnostika",
        [
            "МРТ мозга",
            "МРТ головы",
            "MRI brain",
        ],
    ),
    (
        "КТ органов грудной клетки",
        "diagnostika",
        [
            "КТ грудной клетки",
            "КТ лёгких",
            "КТ легких",
            "МСКТ грудной клетки",
        ],
    ),
    (
        "Флюорография",
        "diagnostika",
        [
            "ФЛГ",
            "Флюрография",
            "Рентген лёгких",
            "Рентген грудной клетки",
        ],
    ),
    # Приём врача
    (
        "Приём терапевта",
        "priyom-vracha",
        [
            "Терапевт",
            "Консультация терапевта",
            "Прием терапевта",
            "Врач терапевт первичный",
            "Первичный прием терапевта",
        ],
    ),
    (
        "Приём педиатра",
        "priyom-vracha",
        [
            "Педиатр",
            "Консультация педиатра",
            "Прием педиатра",
        ],
    ),
    (
        "Приём кардиолога",
        "priyom-vracha",
        [
            "Кардиолог",
            "Консультация кардиолога",
            "Прием кардиолога",
        ],
    ),
    (
        "Приём гинеколога",
        "priyom-vracha",
        [
            "Гинеколог",
            "Консультация гинеколога",
            "Прием гинеколога",
        ],
    ),
    (
        "Приём эндокринолога",
        "priyom-vracha",
        [
            "Эндокринолог",
            "Консультация эндокринолога",
            "Прием эндокринолога",
        ],
    ),
    (
        "Приём невролога",
        "priyom-vracha",
        [
            "Невролог",
            "Невропатолог",
            "Консультация невролога",
        ],
    ),
    (
        "Приём офтальмолога",
        "priyom-vracha",
        [
            "Офтальмолог",
            "Окулист",
            "Консультация офтальмолога",
        ],
    ),
    (
        "Приём хирурга",
        "priyom-vracha",
        [
            "Хирург",
            "Консультация хирурга",
            "Прием хирурга",
        ],
    ),
    (
        "Приём дерматолога",
        "priyom-vracha",
        [
            "Дерматолог",
            "Дерматовенеролог",
            "Консультация дерматолога",
        ],
    ),
    (
        "Приём уролога",
        "priyom-vracha",
        [
            "Уролог",
            "Консультация уролога",
            "Прием уролога",
        ],
    ),
]

# ──────────────────────────────────────────────
# 3. Клиники и источники парсинга
# ──────────────────────────────────────────────
CLINICS_AND_SOURCES = [
    {
        "clinic": {
            "name": "KDL Олимп",
            "slug": "kdl-olimp",
            "city": "Алматы",
            "address": "Несколько адресов",
            "phone": "+7 (727) 339-0-339",
            "working_hours": "Пн-Пт 7:00-20:00, Сб 7:00-18:00, Вс 8:00-16:00",
            "website": "https://www.kdlolymp.kz",
        },
        "sources": [
            {"url": CITY_URLS["almaty"], "parser_key": "kdl", "city_key": "almaty"},
        ],
    },
    {
        "clinic": {
            "name": "KDL Олимп Астана",
            "slug": "kdl-olimp-astana",
            "city": "Астана",
            "address": "Несколько адресов",
            "phone": "+7 (7172) 57-57-57",
            "working_hours": "Пн-Пт 7:00-20:00, Сб 7:00-18:00, Вс 8:00-16:00",
            "website": "https://www.kdlolymp.kz",
        },
        "sources": [
            {"url": CITY_URLS["astana"], "parser_key": "kdl", "city_key": "astana"},
        ],
    },
    {
        "clinic": {
            "name": "Helix",
            "slug": "helix-almaty",
            "city": "Алматы",
            "address": "Несколько адресов",
            "phone": "+7 (727) 339-5-339",
            "working_hours": "Пн-Пт 7:30-20:00, Сб-Вс 8:00-18:00",
            "website": "https://helix.ru",
        },
        "sources": [
            {"url": "https://helix.ru/almaty/catalog/190-vse-analizy", "parser_key": "helix"},
        ],
    },
    {
        "clinic": {
            "name": "Credo Med",
            "slug": "credomedclinic",
            "city": "Алматы",
            "address": "ул. Маркова, 71",
            "phone": "+7 (727) 264-70-70",
            "working_hours": "Пн-Сб 8:00-20:00",
            "website": "https://cmclinic.kz",
        },
        "sources": [
            {"url": "https://cmclinic.kz/pricelist/", "parser_key": "credomedclinic"},
        ],
    },
    {
        "clinic": {
            "name": "InVivo",
            "slug": "invivo-almaty",
            "city": "Алматы",
            "address": "Несколько адресов",
            "phone": "+7 (727) 339-7-339",
            "working_hours": "Пн-Пт 7:00-21:00, Сб-Вс 8:00-20:00",
            "website": "https://invivo.kz",
        },
        "sources": [
            {"url": "https://invivo.kz/ru/almaty/analyzes/", "parser_key": "invivo"},
        ],
    },
]


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "-", text.strip())
    return text


async def seed_categories(session: AsyncSession) -> dict[str, ServiceCategory]:
    cat_map = {}
    for cat_data in CATEGORIES:
        existing = (
            await session.execute(
                select(ServiceCategory).where(ServiceCategory.slug == cat_data["slug"])
            )
        ).scalar_one_or_none()
        if not existing:
            cat = ServiceCategory(**cat_data)
            session.add(cat)
            await session.flush()
            cat_map[cat_data["slug"]] = cat
            print(f"  + Категория: {cat_data['name']}")
        else:
            cat_map[cat_data["slug"]] = existing
    await session.commit()
    return cat_map


async def seed_catalog(session: AsyncSession, cat_map: dict) -> dict[str, ServiceCatalog]:
    catalog_map = {}
    for name, cat_slug, synonyms in SERVICE_CATALOG:
        slug = slugify(name)
        existing = (
            await session.execute(select(ServiceCatalog).where(ServiceCatalog.slug == slug))
        ).scalar_one_or_none()

        if not existing:
            svc = ServiceCatalog(
                name=name,
                slug=slug,
                category_id=cat_map[cat_slug].id,
                is_active=True,
            )
            session.add(svc)
            await session.flush()
            catalog_map[name] = svc

            # Добавляем сам canonical name как синоним
            all_synonyms = [name] + synonyms
            for syn in all_synonyms:
                syn_clean = syn.strip()
                if not syn_clean:
                    continue
                exists_syn = (
                    await session.execute(
                        select(ServiceSynonym).where(ServiceSynonym.synonym == syn_clean)
                    )
                ).scalar_one_or_none()
                if not exists_syn:
                    session.add(ServiceSynonym(service_id=svc.id, synonym=syn_clean))

            print(f"  + Услуга: {name} ({len(synonyms)} синонимов)")
        else:
            catalog_map[name] = existing

    await session.commit()
    return catalog_map


async def seed_clinics(session: AsyncSession) -> list[dict]:
    result = []
    for entry in CLINICS_AND_SOURCES:
        cd = entry["clinic"]
        existing = (
            await session.execute(select(Clinic).where(Clinic.slug == cd["slug"]))
        ).scalar_one_or_none()
        if not existing:
            clinic = Clinic(**cd, is_active=True)
            session.add(clinic)
            await session.flush()
            print(f"  + Клиника: {cd['name']} ({cd['city']})")
        else:
            clinic = existing

        sources = []
        for src_data in entry["sources"]:
            parser_key = src_data["parser_key"]
            url = src_data["url"]
            existing_src = (
                await session.execute(
                    select(ParseSource).where(
                        ParseSource.clinic_id == clinic.id,
                        ParseSource.parser_key == parser_key,
                    )
                )
            ).scalar_one_or_none()
            if not existing_src:
                src = ParseSource(
                    clinic_id=clinic.id,
                    url=url,
                    parser_key=parser_key,
                    format="html",
                    is_active=True,
                )
                session.add(src)
                await session.flush()
                sources.append(src)
                print(f"    + Источник: {parser_key} → {url}")
            else:
                sources.append(existing_src)

        result.append({"clinic": clinic, "sources": sources})

    await session.commit()
    return result


async def run_parsers(session: AsyncSession, clinic_sources: list[dict]):
    parsers = {
        "kdl": KDLParser(),
        "helix": HelixParser(),
        "credomedclinic": CredoMedParser(),
        "invivo": InVivoParser(),
    }
    svc = ParserService(session)

    for entry in clinic_sources:
        for source in entry["sources"]:
            parser = parsers.get(source.parser_key)
            if not parser:
                print(f"  ! Нет парсера для {source.parser_key}")
                continue

            print(f"\n  Парсим {source.parser_key} → {source.url}")
            try:
                items = await parser.parse(source.url)
                print(f"  Найдено: {len(items)} позиций")
                saved = 0
                for item in items:
                    await svc.process_parsed_item(
                        source=source,
                        name_raw=item.name_raw,
                        price_kzt=item.price_kzt,
                        price_raw=item.price_raw,
                        duration_days=item.duration_days,
                    )
                    saved += 1
                await svc.mark_source_parsed(source)
                print(f"  ✓ Сохранено: {saved} позиций")
            except Exception as e:
                print(f"  ✗ Ошибка: {e}")


async def main():
    print("=== MedPrice Seed ===\n")

    async with AsyncSessionLocal() as session:
        print("1. Категории...")
        cat_map = await seed_categories(session)

        print("\n2. Справочник услуг и синонимы...")
        await seed_catalog(session, cat_map)

        print("\n3. Клиники и источники...")
        print("\nCLINICS_AND_SOURCES:")
        for entry in CLINICS_AND_SOURCES:
            print(" -", entry["clinic"]["name"])
        clinic_sources = await seed_clinics(session)

        print("\n4. Запуск парсеров...")
        await run_parsers(session, clinic_sources)

    print("\n=== Готово ===")


if __name__ == "__main__":
    asyncio.run(main())
