from fastapi import APIRouter

from app.web.chart import router as chart_router
from app.web.common import redirect
from app.web.finance_documents import router as documents_router
from app.web.finance_operations import router as operations_router
from app.web.finance_reports import router as reporting_router

router = APIRouter(include_in_schema=False)
router.include_router(chart_router)
router.include_router(documents_router)
router.include_router(operations_router)
router.include_router(reporting_router)


@router.get("/")
def home():
    return redirect("/dashboard")
