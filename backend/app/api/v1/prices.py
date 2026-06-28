from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.price import Price
from app.models.service_catalog import ServiceCatalog

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/history/{service_id}")
async def price_history(service_id: UUID, db: AsyncSession = Depends(get_db)):
    """История цен по услуге — для графика в UI."""
    service = await db.get(ServiceCatalog, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    result = await db.execute(
        select(
            Clinic.name.label("clinic_name"),
            Clinic.city,
            Price.price_kzt,
            Price.parsed_at,
            Price.is_current,
        )
        .join(Clinic, Price.clinic_id == Clinic.id)
        .where(
            Price.catalog_service_id == service_id,
            Clinic.is_active.is_(True),
        )
        .order_by(Price.parsed_at.desc())
        .limit(200)
    )
    rows = result.mappings().all()

    # Дедупликация: для каждой клиники оставляем только is_current=True
    # и не более 5 исторических записей
    seen: dict[str, int] = {}
    history = []
    for row in rows:
        key = row.clinic_name
        seen[key] = seen.get(key, 0) + 1
        # Пропускаем если это не текущая цена и уже есть 3+ записей по этой клинике
        if not row.is_current and seen[key] > 3:
            continue
        history.append(
            {
                "clinic_name": row.clinic_name,
                "city": row.city,
                "price_kzt": float(row.price_kzt),
                "parsed_at": row.parsed_at.isoformat(),
                "is_current": row.is_current,
            }
        )

    return {
        "service_id": str(service_id),
        "service_name": service.name,
        "history": history,
    }
