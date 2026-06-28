from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.price import Price
from app.models.service_catalog import ServiceCatalog
from app.models.service_category import ServiceCategory

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/")
async def search_services(
    q: str = Query(..., min_length=1, description="Название услуги"),
    city: str | None = Query(None),
    category_slug: str | None = Query(None),
    price_min: float | None = Query(None),
    price_max: float | None = Query(None),
    sort: str = Query("price_asc", enum=["price_asc", "price_desc", "updated_desc"]),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """
    Основной поиск: услуга → список клиник с ценами.
    """
    query = (
        select(
            Price.price_kzt,
            Price.parsed_at,
            Clinic.id.label("clinic_id"),
            Clinic.name.label("clinic_name"),
            Clinic.city,
            Clinic.address,
            Clinic.phone,
            Clinic.working_hours,
            Clinic.website,
            ServiceCatalog.id.label("service_id"),
            ServiceCatalog.name.label("service_name"),
            ServiceCategory.name.label("category_name"),
        )
        .join(Clinic, Price.clinic_id == Clinic.id)
        .join(ServiceCatalog, Price.catalog_service_id == ServiceCatalog.id)
        .join(ServiceCategory, ServiceCatalog.category_id == ServiceCategory.id)
        .where(
            Price.is_current.is_(True),
            Clinic.is_active.is_(True),
            ServiceCatalog.is_active.is_(True),
            ServiceCatalog.name.ilike(f"%{q}%"),
        )
    )

    if city:
        query = query.where(Clinic.city.ilike(f"%{city}%"))

    if category_slug:
        query = query.where(ServiceCategory.slug == category_slug)

    if price_min is not None:
        query = query.where(Price.price_kzt >= price_min)

    if price_max is not None:
        query = query.where(Price.price_kzt <= price_max)

    if sort == "price_asc":
        query = query.order_by(Price.price_kzt.asc())
    elif sort == "price_desc":
        query = query.order_by(Price.price_kzt.desc())
    elif sort == "updated_desc":
        query = query.order_by(Price.parsed_at.desc())

    # Общее кол-во для пагинации
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()

    result = await db.execute(query.limit(limit).offset(offset))
    rows = result.mappings().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "results": [
            {
                "clinic_id": str(row.clinic_id),
                "clinic_name": row.clinic_name,
                "city": row.city,
                "address": row.address,
                "phone": row.phone,
                "working_hours": row.working_hours,
                "website": row.website,
                "service_id": str(row.service_id),
                "service_name": row.service_name,
                "category": row.category_name,
                "price_kzt": float(row.price_kzt),
                "parsed_at": row.parsed_at.isoformat(),
            }
            for row in rows
        ],
    }


@router.get("/autocomplete")
async def autocomplete(
    q: str = Query(..., min_length=1),
    limit: int = Query(10, le=20),
    db: AsyncSession = Depends(get_db),
):
    q_lower = q.lower()

    similarity_score = func.similarity(func.lower(ServiceCatalog.name), q_lower)
    word_sim_score = func.word_similarity(q_lower, func.lower(ServiceCatalog.name))

    # CASE WHEN вместо CAST(bool AS FLOAT) — PostgreSQL не поддерживает такой каст
    priority = func.coalesce(
        func.nullif(case((ServiceCatalog.name.ilike(f"%{q}%"), 3.0), else_=0.0), 0.0),
        func.nullif(case((word_sim_score > 0.3, 2.0), else_=0.0), 0.0),
        case((similarity_score > 0.15, 1.0), else_=0.0),
    )

    result = await db.execute(
        select(
            ServiceCatalog.id,
            ServiceCatalog.name,
            ServiceCategory.name.label("category"),
        )
        .join(ServiceCategory, ServiceCatalog.category_id == ServiceCategory.id)
        .where(
            ServiceCatalog.is_active.is_(True),
            or_(
                ServiceCatalog.name.ilike(f"%{q}%"),
                word_sim_score > 0.3,
                similarity_score > 0.15,
            ),
        )
        .order_by(priority.desc(), word_sim_score.desc(), ServiceCatalog.name)
        .limit(limit)
    )
    rows = result.mappings().all()

    return [{"id": str(row.id), "name": row.name, "category": row.category} for row in rows]
