from fastapi import APIRouter
from app.ai.providers import get_provider, ProviderError
from app.core.config import settings

router = APIRouter(prefix="/api/v1/ai", tags=["AI Core"])


@router.get("/health")
def ai_health():
    try:
        status = get_provider().health()
    except ProviderError as exc:
        status = {"available": False, "error": str(exc)}
    return {
        **status,
        "enabled": settings.ai_enabled,
        "deployment": "local" if settings.ai_provider == "ollama" else "configured-provider",
    }
