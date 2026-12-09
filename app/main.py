from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import documents
from app.api.routes import ai, auth, chart, companies, financial, ledger, reports, intelligence, banking
from app.core.config import settings
from app.web import routes as web
from app.web.common import static_files
from app.web.operations_status import (
    handled_http_problem,
    handled_validation_problem,
    observe,
)
from app.web.operations_status import router as status_router
from app.web.preview import router as preview_router

app = FastAPI(title=settings.app_name, version="0.10.3")
app.middleware("http")(observe)
app.add_exception_handler(StarletteHTTPException, handled_http_problem)
app.add_exception_handler(RequestValidationError, handled_validation_problem)
app.include_router(status_router)
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(chart.router)
app.include_router(ai.router)
app.include_router(intelligence.router)
app.include_router(documents.router)
app.include_router(financial.router)
app.include_router(banking.router)
app.include_router(reports.router)
app.include_router(ledger.router)
app.mount("/static", static_files, name="static")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "hesabyar-ai-backend", "version": "0.10.2"}


app.include_router(preview_router)
app.include_router(web.router)
