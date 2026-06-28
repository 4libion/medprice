from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.price import Price
from app.models.service_catalog import ServiceCatalog

router = APIRouter(prefix="/clinics", tags=["clinics"])


@router.get("/{clinic_id}")
async def get_clinic(clinic_id: UUID, db: AsyncSession = Depends(get_db)):
    """Карточка клиники со всеми актуальными услугами и ценами."""
    clinic = await db.get(Clinic, clinic_id)
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    result = await db.execute(
        select(
            ServiceCatalog.name.label("service_name"),
            Price.price_kzt,
            Price.parsed_at,
        )
        .join(Price, Price.catalog_service_id == ServiceCatalog.id)
        .where(
            Price.clinic_id == clinic_id,
            Price.is_current.is_(True),
        )
        .order_by(ServiceCatalog.name)
    )
    services = result.mappings().all()

    return {
        "id": str(clinic.id),
        "name": clinic.name,
        "city": clinic.city,
        "address": clinic.address,
        "phone": clinic.phone,
        "working_hours": clinic.working_hours,
        "website": clinic.website,
        "services": [
            {
                "name": row.service_name,
                "price_kzt": float(row.price_kzt),
                "parsed_at": row.parsed_at.isoformat(),
            }
            for row in services
        ],
    }
