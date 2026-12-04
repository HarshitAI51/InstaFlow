"""Account-aware CSV bulk import, validation preview, and template download endpoints."""
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.database.models import ImportBatch, VideoJob
from app.services.csv_service import CSVImportService

router = APIRouter(prefix="/imports", tags=["Imports"])


class TemplateRequest(BaseModel):
    folder_path: str


@router.post("/template")
def generate_csv_template(payload: TemplateRequest):
    """Generate a pre-filled CSV template from a local Windows folder of videos."""
    csv_text = CSVImportService.generate_template_for_folder(payload.folder_path)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=instaflow_template.csv"},
    )


@router.post("/preview")
async def preview_csv_import(
    file: UploadFile = File(...),
    account_id: int = Form(...),
    local_folder: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """Validate CSV manifest against local files and existing account queue without saving."""
    raw = await file.read()
    try:
        csv_text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = raw.decode("latin-1")

    return CSVImportService().parse_and_validate(
        db=db,
        csv_content=csv_text,
        account_id=account_id,
        local_folder=local_folder,
    )


@router.post("/csv")
async def confirm_csv_import(
    file: UploadFile = File(...),
    account_id: int = Form(...),
    local_folder: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """Confirm CSV import, persist VideoJobs for the target account, and assign daily slots."""
    raw = await file.read()
    try:
        csv_text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = raw.decode("latin-1")

    return CSVImportService().confirm_import(
        db=db,
        csv_filename=file.filename or "import.csv",
        csv_content=csv_text,
        account_id=account_id,
        local_folder=local_folder,
    )


@router.get("")
def list_import_batches(
    account_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """List historical batch import records, optionally filtered by account."""
    query = db.query(ImportBatch)
    if account_id is not None:
        query = query.filter(ImportBatch.account_id == account_id)
    batches = query.order_by(ImportBatch.imported_at.desc()).all()
    return [
        {
            "id": b.id,
            "account_id": b.account_id,
            "filename": b.filename,
            "total_rows": b.total_rows,
            "successful_rows": b.successful_rows,
            "failed_rows": b.failed_rows,
            "imported_at": b.imported_at.isoformat() if b.imported_at else None,
        }
        for b in batches
    ]


@router.get("/{batch_id}")
def get_import_batch(batch_id: int, db: Session = Depends(get_db)):
    """Get details and associated videos for a specific import batch."""
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")

    videos = db.query(VideoJob).filter(VideoJob.batch_id == batch_id).all()
    return {
        "id": batch.id,
        "account_id": batch.account_id,
        "filename": batch.filename,
        "total_rows": batch.total_rows,
        "successful_rows": batch.successful_rows,
        "failed_rows": batch.failed_rows,
        "imported_at": batch.imported_at.isoformat() if batch.imported_at else None,
        "videos_count": len(videos),
    }
