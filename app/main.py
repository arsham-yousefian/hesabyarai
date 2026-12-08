from fastapi import FastAPI

from app.api.routes import auth, chart, companies, ai, financial, reports
from app.core.config import settings
from app.web import routes as web
from app.web.common import static_files
from app.web.preview import router as preview_router

app = FastAPI(title=settings.app_name, version="0.2.0")
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(chart.router)
app.include_router(ai.router)
app.include_router(financial.router)
app.include_router(reports.router)
app.mount("/static", static_files, name="static")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "hesabyar-ai-backend"}


app.include_router(preview_router)
app.include_router(web.router)
