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


SIMILARITY_THRESHOLD = 0.75
EMBEDDING_MODEL = "text-embedding-3-small"
BATCH_SIZE = 100 


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


async def get_embeddings(client: AsyncOpenAI, texts: list[str]) -> list[list[float]]:
    response = await client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
    )
    items = sorted(response.data, key=lambda x: x.index)
    return [item.embedding for item in items]


async def main():
    print("=== AI Нормализация через OpenAI Embeddings ===\n")

    client = AsyncOpenAI(api_key=settings.openai_api_key)

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(ServiceCatalog).where(ServiceCatalog.is_active == True)
        )
        catalog = result.scalars().all()
        print(f"Каталог услуг: {len(catalog)} позиций")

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

        print("Получаем embeddings для каталога...")
        catalog_names = [svc.name for svc in catalog]
        catalog_embeddings = await get_embeddings(client, catalog_names)
        print(f"  ✓ {len(catalog_embeddings)} embeddings получено\n")

        print("Получаем embeddings для unmatched услуг...")
        raw_names = [r.name_raw for r in unmatched]
        raw_embeddings = []
        for i in range(0, len(raw_names), BATCH_SIZE):
            batch = raw_names[i : i + BATCH_SIZE]
            batch_embeddings = await get_embeddings(client, batch)
            raw_embeddings.extend(batch_embeddings)
            print(f"  Обработано: {min(i + BATCH_SIZE, len(raw_names))}/{len(raw_names)}")
        print("  ✓ Готово\n")

        price_svc = PriceService(session)
        matched_count = 0
        skipped_count = 0

        print("Матчинг и сохранение...")
        for raw_service, raw_emb in zip(unmatched, raw_embeddings, strict=False):
            similarities = [cosine_similarity(raw_emb, cat_emb) for cat_emb in catalog_embeddings]
            best_idx = similarities.index(max(similarities))
            best_score = similarities[best_idx]
            best_match = catalog[best_idx]

            if best_score >= SIMILARITY_THRESHOLD:
                raw_service.catalog_service_id = best_match.id
                session.add(raw_service)
                await session.flush()

                if raw_service.price_kzt is not None:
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
