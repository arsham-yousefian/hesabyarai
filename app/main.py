from fastapi import FastAPI
from app.api.routes import auth, companies
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.2.0")
app.include_router(auth.router)
app.include_router(companies.router)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "hesabyar-ai-backend"}
