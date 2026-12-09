from fastapi import APIRouter, Request
from app.web.common import Db, current_user

from app.web.auth_pages import router as auth_router
from app.web.ledger_control import router as ledger_router
from app.web.chart import router as chart_router
from app.web.common import redirect
from app.web.finance_documents import router as documents_router
from app.web.finance_operations import router as operations_router
from app.web.finance_reports import router as reporting_router

from app.web.data_import import router as import_router
from app.web.setup import router as setup_router

router = APIRouter(include_in_schema=False)
router.include_router(auth_router)
router.include_router(import_router)
router.include_router(setup_router)
router.include_router(ledger_router)
router.include_router(chart_router)
router.include_router(documents_router)
router.include_router(operations_router)
router.include_router(reporting_router)


@router.get("/")
def home(request: Request, db: Db):
    return redirect("/dashboard" if current_user(request,db) else "/login")
