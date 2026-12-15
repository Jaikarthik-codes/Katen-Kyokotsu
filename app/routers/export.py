from fastapi import APIRouter, Depends, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.db.session import get_db
from app.deps import require_device
from app.services.export import build_export, entries_csv

router = APIRouter(tags=["export"], dependencies=[Depends(require_device)])


@router.get("/export.json")
def export_json(db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(build_export(db, clock.now())))


@router.get("/export/entries.csv")
def export_entries_csv(db: Session = Depends(get_db)) -> Response:
    return Response(
        content=entries_csv(db),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="routine-entries.csv"'},
    )
