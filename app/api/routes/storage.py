"""Temporary Cloudflare R2 storage monitoring and cleanup endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.database.models import TemporaryStorageObject
from app.providers.storage.cloudflare_r2 import CloudflareR2Provider
from app.services.storage_service import TemporaryStorageService

router = APIRouter(prefix="/storage", tags=["Storage"])


@router.get("/status")
def get_storage_status(db: Session = Depends(get_db)):
    """Return R2 configuration status, active temporary objects, and cleanup warnings (no secrets)."""
    service = TemporaryStorageService()
    summary = service.get_monitoring_summary(db)
    recent_objects = (
        db.query(TemporaryStorageObject)
        .order_by(TemporaryStorageObject.uploaded_at.desc())
        .limit(20)
        .all()
    )
    summary["recent_objects"] = [
        {
            "id": obj.id,
            "account_id": obj.account_id,
            "video_job_id": obj.video_job_id,
            "object_key": obj.object_key,
            "size_mb": round(obj.size_bytes / (1024 * 1024), 2),
            "cleanup_status": obj.cleanup_status,
            "retain_until": obj.retain_until.isoformat() if obj.retain_until else None,
            "cleanup_attempts": obj.cleanup_attempts,
            "last_error": obj.last_error,
            "uploaded_at": obj.uploaded_at.isoformat() if obj.uploaded_at else None,
            "cleaned_at": obj.cleaned_at.isoformat() if obj.cleaned_at else None,
        }
        for obj in recent_objects
    ]
    return summary


@router.post("/cleanup")
def trigger_orphan_cleanup(db: Session = Depends(get_db)):
    """Run immediate cleanup for expired and orphaned temporary R2 objects."""
    stats = TemporaryStorageService().run_orphan_cleanup(db)
    return {"message": "Storage cleanup executed", "stats": stats}


@router.post("/test")
def test_r2_connection():
    """Verify Cloudflare R2 credentials and bucket reachability without exposing keys."""
    provider = CloudflareR2Provider()
    if not provider.is_configured():
        return {
            "ok": False,
            "message": "Cloudflare R2 environment variables are incomplete in .env.",
        }
    objects = provider.list_objects()
    return {
        "ok": True,
        "bucket": provider.bucket_name,
        "remote_temp_objects": len(objects),
        "message": f"Connected to R2 bucket '{provider.bucket_name}'.",
    }
