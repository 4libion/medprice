"""
AI-нормализация через OpenAI embeddings.

Для каждого unmatched raw_service находит ближайшую услугу из service_catalog
по косинусному сходству embeddings.

Запуск:
    docker exec medprice-backend uv run python -m scripts.ai_normalize
"""

import asyncio
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from openai import AsyncOpenAI
from sqlalchemy import select, text

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.raw_service import RawService
from app.models.service_catalog import ServiceCatalog
from app.services.price_service import PriceService

# ── Настройки ──────────────────────────────────────────────
SIMILARITY_THRESHOLD = 0.75  # ниже — не матчим
EMBEDDING_MODEL = "text-embedding-3-small"
BATCH_SIZE = 100  # сколько raw за один вызов API
# ───────────────────────────────────────────────────────────


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


async def get_embeddings(client: AsyncOpenAI, texts: list[str]) -> list[list[float]]:
    """Получаем embeddings батчем."""
    response = await client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
    )
    # Сортируем по индексу на случай если API вернул не по порядку
    items = sorted(response.data, key=lambda x: x.index)
    return [item.embedding for item in items]


async def main():
    print("=== AI Нормализация через OpenAI Embeddings ===\n")

    client = AsyncOpenAI(api_key=settings.openai_api_key)

    async with AsyncSessionLocal() as session:
        # 1. Загружаем весь service_catalog
        result = await session.execute(
            select(ServiceCatalog).where(ServiceCatalog.is_active == True)
        )
        catalog = result.scalars().all()
        print(f"Каталог услуг: {len(catalog)} позиций")

        # 2. Загружаем unmatched raw_services
        result = await session.execute(
            select(RawService).where(
                RawService.catalog_service_id == None,
                RawService.is_active == True,
            )
        )
        unmatched = result.scalars().all()
        print(f"Ненормализованных raw_services: {len(unmatched)}\n")

        if not unmatched:
            print("Всё уже нормализовано!")
            return

        # 3. Embeddings для каталога
        print("Получаем embeddings для каталога...")
        catalog_names = [svc.name for svc in catalog]
        catalog_embeddings = await get_embeddings(client, catalog_names)
        print(f"  ✓ {len(catalog_embeddings)} embeddings получено\n")

        # 4. Embeddings для unmatched батчами
        print("Получаем embeddings для unmatched услуг...")
        raw_names = [r.name_raw for r in unmatched]
        raw_embeddings = []
        for i in range(0, len(raw_names), BATCH_SIZE):
            batch = raw_names[i : i + BATCH_SIZE]
            batch_embeddings = await get_embeddings(client, batch)
            raw_embeddings.extend(batch_embeddings)
            print(f"  Обработано: {min(i + BATCH_SIZE, len(raw_names))}/{len(raw_names)}")
        print("  ✓ Готово\n")

        # 5. Матчинг: для каждого raw — ищем ближайший каталог
        price_svc = PriceService(session)
        matched_count = 0
        skipped_count = 0

        print("Матчинг и сохранение...")
        for raw_service, raw_emb in zip(unmatched, raw_embeddings, strict=False):
            # Считаем similarity со всеми позициями каталога
            similarities = [cosine_similarity(raw_emb, cat_emb) for cat_emb in catalog_embeddings]
            best_idx = similarities.index(max(similarities))
            best_score = similarities[best_idx]
            best_match = catalog[best_idx]

            if best_score >= SIMILARITY_THRESHOLD:
                # Обновляем raw_service
                raw_service.catalog_service_id = best_match.id
                session.add(raw_service)
                await session.flush()

                # Сохраняем цену если есть
                if raw_service.price_kzt is not None:
                    # Получаем clinic_id через source
                    r = await session.execute(
                        text("SELECT clinic_id FROM parse_sources WHERE id = :sid"),
                        {"sid": raw_service.source_id},
                    )
                    clinic_id = r.scalar()
                    if clinic_id:
                        await price_svc.save_price(
                            clinic_id=clinic_id,
                            catalog_service_id=best_match.id,
                            raw_service_id=raw_service.id,
                            price_kzt=raw_service.price_kzt,
                        )

                matched_count += 1
                print(f"  ✓ [{best_score:.2f}] {raw_service.name_raw[:45]:<45} → {best_match.name}")
            else:
                skipped_count += 1

        await session.commit()

        print("\n=== Результат ===")
        print(f"Нормализовано:  {matched_count}")
        print(f"Пропущено:      {skipped_count} (similarity < {SIMILARITY_THRESHOLD})")


if __name__ == "__main__":
    asyncio.run(main())
