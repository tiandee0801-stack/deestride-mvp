from fastapi import APIRouter

from ..core.config import get_settings

router = APIRouter(tags=["system"])


@router.get("/health")
def system_health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "module": "system",
        "service": settings.APP_NAME,
        "env": settings.APP_ENV,
    }
