"""
AI-нормализация через GPT-4o-mini.
Запуск:
    docker exec medprice-backend uv run python -m scripts.ai_normalize_v2
"""

import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from openai import AsyncOpenAI
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.raw_service import RawService
from app.models.service_catalog import ServiceCatalog
from app.models.service_category import ServiceCategory
from app.models.service_synonym import ServiceSynonym
from app.services.price_service import PriceService

BATCH_SIZE = 60
MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """Ты — эксперт по медицинской номенклатуре услуг в Казахстане.
Твоя задача — сгруппировать список сырых названий медицинских услуг из разных клиник
в единый нормализованный справочник.

СТРОГИЕ ПРАВИЛА:
1. Одна canonical_name — это одна уникальная медицинская услуга, независимо от того
   как её называют разные клиники.
2. Canonical_name пиши на русском, кратко и стандартно (как в медицинском справочнике).
   Пример: "Общий анализ крови", "УЗИ брюшной полости", "Приём терапевта".
3. Категория ТОЛЬКО из этого списка:
   - "Лаборатория" — анализы крови, мочи, кала, биохимия, гормоны, ПЦР
   - "Диагностика" — УЗИ, МРТ, КТ, рентген, ЭКГ, эндоскопия
   - "Приём врача" — консультации и приёмы специалистов
   - "Процедура" — инъекции, капельницы, перевязки, физиотерапия
   - "Стоматология" — все зубные услуги
   - "Хирургия" — операции, вмешательства под анестезией
   - "Другое" — всё что не подходит под остальные категории
4. В synonyms включай ВСЕ варианты написания из входного списка которые относятся
   к этой услуге, включая аббревиатуры, латинские названия, разговорные варианты.
5. Если услуга уже есть в existing_catalog — используй точно такой же canonical_name
   и добавь новые синонимы. Не создавай дубли.
6. Не объединяй разные услуги в одну. "Билирубин общий" и "Билирубин прямой" —
   это РАЗНЫЕ услуги.
7. Пакеты услуг ("Пакет Здоровье", "Check-up") — категория "Другое".
8. Если название явно мусорное (например просто "(без стоимости наркоза)") —
   пропусти его, не включай в результат.

Отвечай СТРОГО в формате JSON-массива, без markdown, без ```, без пояснений."""

USER_PROMPT_TEMPLATE = """Существующий каталог (не дублируй canonical_name, только расширяй синонимами):
{existing_catalog}

Сгруппируй эти сырые названия услуг из клиник Казахстана:
{raw_names}"""


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s.strip())
    return s[:100]


async def load_catalog(session: AsyncSession) -> list[dict]:
    """Загружает каталог с категориями через JOIN (без lazy loading)."""
    rows = (
        await session.execute(
            text("""
        SELECT sc.name, scat.name as category
        FROM service_catalog sc
        JOIN service_categories scat ON sc.category_id = scat.id
        WHERE sc.is_active = true
    """)
        )
    ).fetchall()
    return [{"name": r[0], "category": r[1]} for r in rows]


async def call_gpt(
    client: AsyncOpenAI, existing_catalog: list[dict], raw_names: list[str]
) -> list[dict]:
    existing_str = "\n".join(f"- {c['name']} ({c['category']})" for c in existing_catalog)
    raw_str = "\n".join(f"- {name}" for name in raw_names)

    response = await client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": USER_PROMPT_TEMPLATE.format(
                    existing_catalog=existing_str,
                    raw_names=raw_str,
                ),
            },
        ],
    )

    content = response.choices[0].message.content.strip()
    content = re.sub(r"^```json\s*", "", content)
    content = re.sub(r"^```\s*", "", content)
    content = re.sub(r"\s*```$", "", content)
    return json.loads(content)


async def save_results(
    session: AsyncSession, results: list[dict], cat_map: dict
) -> tuple[int, int]:
    saved_services = 0
    saved_synonyms = 0

    for item in results:
        canonical_name = item.get("canonical_name", "").strip()
        category_name = item.get("category", "Другое").strip()
        synonyms = item.get("synonyms", [])

        if not canonical_name:
            continue

        cat = cat_map.get(category_name) or cat_map.get("Другое")
        slug = slugify(canonical_name)

        existing = (
            await session.execute(select(ServiceCatalog).where(ServiceCatalog.slug == slug))
        ).scalar_one_or_none()

        if not existing:
            svc = ServiceCatalog(name=canonical_name, slug=slug, category_id=cat.id, is_active=True)
            session.add(svc)
            await session.flush()
            saved_services += 1
        else:
            svc = existing

        for syn in [canonical_name] + synonyms:
            syn = syn.strip()
            if not syn:
                continue
            exists_syn = (
                await session.execute(select(ServiceSynonym).where(ServiceSynonym.synonym == syn))
            ).scalar_one_or_none()
            if not exists_syn:
                session.add(ServiceSynonym(service_id=svc.id, synonym=syn))
                saved_synonyms += 1

    await session.commit()
    return saved_services, saved_synonyms


async def renormalize_unmatched(session: AsyncSession) -> int:
    from app.services.normalization_service import NormalizationService

    norm = NormalizationService(session)
    price_svc = PriceService(session)

    rows = (
        await session.execute(
            text("""
        SELECT rs.id, rs.name_raw, rs.price_kzt, ps.clinic_id
        FROM raw_services rs
        JOIN parse_sources ps ON rs.source_id = ps.id
        WHERE rs.catalog_service_id IS NULL AND rs.is_active = true
    """)
        )
    ).fetchall()

    matched = 0
    for raw_id, name_raw, price_kzt, clinic_id in rows:
        hit = await norm.match(raw_id, name_raw)
        if hit and price_kzt:
            r2 = await session.execute(
                text("SELECT catalog_service_id FROM raw_services WHERE id = :id"), {"id": raw_id}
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
    return matched


async def main():
    print("=== AI Нормализация v2 (GPT-4o-mini) ===\n")
    client = AsyncOpenAI(api_key=settings.openai_api_key)

    async with AsyncSessionLocal() as session:
        existing_catalog = await load_catalog(session)
        print(f"Текущий каталог: {len(existing_catalog)} услуг")

        cat_map = {
            c.name: c for c in (await session.execute(select(ServiceCategory))).scalars().all()
        }

        unmatched = (
            (
                await session.execute(
                    select(RawService).where(
                        RawService.catalog_service_id == None, RawService.is_active == True
                    )
                )
            )
            .scalars()
            .all()
        )

        seen, unique_names = set(), []
        for r in unmatched:
            if r.name_raw not in seen:
                seen.add(r.name_raw)
                unique_names.append(r.name_raw)

        total_batches = (len(unique_names) + BATCH_SIZE - 1) // BATCH_SIZE
        print(f"Unmatched уникальных: {len(unique_names)} → {total_batches} батчей\n")

        total_services = total_synonyms = 0

        for i in range(0, len(unique_names), BATCH_SIZE):
            batch = unique_names[i : i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1
            print(
                f"Батч {batch_num}/{total_batches} ({len(batch)} названий)...", end=" ", flush=True
            )

            try:
                results = await call_gpt(client, existing_catalog, batch)
                s, syn = await save_results(session, results, cat_map)
                total_services += s
                total_synonyms += syn
                print(f"+{s} услуг, +{syn} синонимов")
                existing_catalog = await load_catalog(session)
            except Exception as e:
                print(f"✗ Ошибка: {e}")
                continue

        print(f"\nДобавлено: {total_services} услуг, {total_synonyms} синонимов")

        print("\nПовторная нормализация...")
        matched = await renormalize_unmatched(session)
        print(f"Нормализовано: {matched}")

        total = (
            await session.execute(text("SELECT COUNT(*) FROM prices WHERE is_current = true"))
        ).scalar()
        print(f"\nИтого актуальных цен: {total}")

        rows = (
            await session.execute(
                text("""
            SELECT c.name, COUNT(p.id) FROM prices p
            JOIN clinics c ON p.clinic_id = c.id
            WHERE p.is_current = true GROUP BY c.name ORDER BY COUNT(p.id) DESC
        """)
            )
        ).fetchall()
        print("По клиникам:")
        for row in rows:
            print(f"  {row[0]}: {row[1]}")


if __name__ == "__main__":
    asyncio.run(main())
