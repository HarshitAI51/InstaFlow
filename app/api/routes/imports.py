"""Batch import endpoints."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import Optional
from app.api.dependencies import get_db
from app.database.models import ImportBatch, VideoJob
from app.core.logging import logger

router = APIRouter(prefix="/imports", tags=["Imports"])


@router.get("")
def list_import_batches(db: Session = Depends(get_db)):
    """List historical batch import records."""
    batches = db.query(ImportBatch).order_by(ImportBatch.imported_at.desc()).all()
    return [
        {
            "id": b.id,
            "filename": b.filename,
            "total_rows": b.total_rows,
            "successful_rows": b.successful_rows,
            "failed_rows": b.failed_rows,
            "imported_at": b.imported_at.isoformat() if b.imported_at else None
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
        "filename": batch.filename,
        "total_rows": batch.total_rows,
        "successful_rows": batch.successful_rows,
        "failed_rows": batch.failed_rows,
        "imported_at": batch.imported_at.isoformat() if batch.imported_at else None,
        "videos_count": len(videos)
    }
