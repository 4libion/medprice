from fastapi import APIRouter

from app.api.v1 import clinics, prices, search

router = APIRouter(prefix="/api/v1")
router.include_router(search.router)
router.include_router(clinics.router)
router.include_router(prices.router)
