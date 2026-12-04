"""Account-aware CSV import, validation, preview, and template generation service."""
import csv
import io
from pathlib import Path
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidCSVFormatError
from app.core.logging import logger
from app.database.models import ImportBatch, InstagramAccount, JobStatus, PublishingLog, VideoJob
from app.providers.video_sources.local import LocalVideoProvider, SUPPORTED_VIDEO_EXTENSIONS
from app.services.queue_service import QueueService

REQUIRED_COLUMNS = {"filename", "source", "caption", "hashtags"}
MAX_CSV_CAPTION_LEN = 2200


class CSVImportService:
    """Parses, validates, previews, and imports bulk Reel CSV manifests per account."""

    def __init__(self):
        self.local_provider = LocalVideoProvider()
        self.queue_service = QueueService()

    @staticmethod
    def generate_template_for_folder(folder_path: str) -> str:
        """Scan a local folder and produce a ready-to-edit CSV manifest for all videos."""
        provider = LocalVideoProvider()
        videos = provider.list_videos(folder_path)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["filename", "source", "caption", "hashtags"])
        for idx, vid in enumerate(videos, start=1):
            stem_title = Path(vid.filename).stem.replace("_", " ").replace("-", " ").strip()
            writer.writerow([
                vid.filename,
                "local",
                f"{stem_title or f'Reel #{idx}'}",
                "#reels #instagram",
            ])
        return output.getvalue()

    def parse_and_validate(
        self,
        db: Session,
        csv_content: str,
        account_id: int,
        local_folder: Optional[str] = None,
    ) -> Dict:
        """Validate CSV headers, rows, duplicates, and local file availability."""
        if not csv_content or not csv_content.strip():
            raise InvalidCSVFormatError("CSV file is empty.")

        account = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
        if not account:
            raise InvalidCSVFormatError(f"Target Instagram account ID {account_id} does not exist.")

        reader = csv.DictReader(io.StringIO(csv_content.lstrip("\ufeff")))
        if not reader.fieldnames:
            raise InvalidCSVFormatError("CSV header row is missing.")

        normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
        missing_cols = REQUIRED_COLUMNS - normalized_headers
        if missing_cols:
            raise InvalidCSVFormatError(
                f"Missing required CSV columns: {', '.join(sorted(missing_cols))}. "
                f"Expected: filename,source,caption,hashtags"
            )

        # Build lookup of files inside selected folder if supplied
        folder_files: Dict[str, Path] = {}
        if local_folder:
            folder_p = Path(local_folder)
            if not folder_p.exists() or not folder_p.is_dir():
                raise InvalidCSVFormatError(f"Selected local folder does not exist: {local_folder}")
            for item in folder_p.iterdir():
                if item.is_file():
                    folder_files[item.name.lower()] = item.resolve()

        # Existing filenames for this account (prevent accidental duplicates)
        existing_filenames = {
            row[0].lower()
            for row in db.query(VideoJob.filename)
            .filter(VideoJob.account_id == account_id)
            .filter(VideoJob.status != JobStatus.CANCELLED.value)
            .all()
        }

        seen_in_csv = set()
        valid_rows: List[Dict] = []
        errors: List[Dict] = []
        preview_rows: List[Dict] = []

        # Continue sequence numbering after highest existing sequence for this account
        max_seq = (
            db.query(VideoJob.sequence_number)
            .filter(VideoJob.account_id == account_id)
            .order_by(VideoJob.sequence_number.desc())
            .first()
        )
        next_seq = (max_seq[0] if max_seq else 0) + 1

        for row_idx, raw_row in enumerate(reader, start=2):
            row = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in raw_row.items() if k}
            filename = row.get("filename", "")
            source = (row.get("source", "") or "local").lower()
            caption = row.get("caption", "")
            hashtags = row.get("hashtags", "")

            row_errors: List[str] = []
            resolved_path: Optional[str] = None
            size_mb: Optional[float] = None

            if not filename:
                row_errors.append("Missing filename")
            if not caption:
                row_errors.append("Missing caption")
            elif len(caption) + len(hashtags) + 2 > MAX_CSV_CAPTION_LEN:
                row_errors.append("Caption + hashtags exceed Instagram's 2200-character limit")

            if source not in ("local", "drive"):
                row_errors.append(f"Invalid source '{source}' (supported: local, drive)")
            elif source == "drive":
                row_errors.append("Google Drive source is not enabled for local-only workflow; use 'local'.")

            if filename:
                lower_name = filename.lower()
                if lower_name in seen_in_csv:
                    row_errors.append(f"Duplicate filename in CSV: {filename}")
                elif lower_name in existing_filenames:
                    row_errors.append(f"Duplicate: '{filename}' already queued or published for this account")
                seen_in_csv.add(lower_name)

                ext = Path(filename).suffix.lower()
                if ext and ext not in SUPPORTED_VIDEO_EXTENSIONS:
                    row_errors.append(f"Unsupported video format '{ext}' (allowed: .mp4, .mov, .m4v)")

                if source == "local" and not row_errors:
                    candidate_path: Optional[Path] = None
                    if Path(filename).is_absolute():
                        candidate_path = Path(filename)
                    elif lower_name in folder_files:
                        candidate_path = folder_files[lower_name]
                    elif local_folder:
                        candidate_path = Path(local_folder) / filename

                    if not candidate_path or not candidate_path.exists() or not candidate_path.is_file():
                        row_errors.append(f"Missing local file: {filename}")
                    elif candidate_path.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
                        row_errors.append(f"Unsupported format: {candidate_path.suffix}")
                    else:
                        resolved_path = str(candidate_path.resolve())
                        size_mb = round(candidate_path.stat().st_size / (1024 * 1024), 2)

            record = {
                "row_number": row_idx,
                "filename": Path(filename).name if filename else "",
                "source": source,
                "source_reference": resolved_path,
                "caption": caption,
                "hashtags": hashtags,
                "size_mb": size_mb,
                "sequence_number": next_seq if not row_errors else None,
                "valid": len(row_errors) == 0,
                "errors": row_errors,
            }
            preview_rows.append(record)
            if row_errors:
                errors.append({"row_number": row_idx, "filename": filename, "errors": row_errors})
            else:
                valid_rows.append(record)
                next_seq += 1

        return {
            "account_id": account_id,
            "account_name": account.account_name,
            "total_rows": len(preview_rows),
            "valid_count": len(valid_rows),
            "error_count": len(errors),
            "preview": preview_rows,
            "errors": errors,
        }

    def confirm_import(
        self,
        db: Session,
        csv_filename: str,
        csv_content: str,
        account_id: int,
        local_folder: Optional[str] = None,
    ) -> Dict:
        """Validate, persist ImportBatch and VideoJob records, and schedule independent slots."""
        report = self.parse_and_validate(
            db=db,
            csv_content=csv_content,
            account_id=account_id,
            local_folder=local_folder,
        )
        valid_rows = [r for r in report["preview"] if r["valid"]]

        batch = ImportBatch(
            account_id=account_id,
            filename=csv_filename,
            total_rows=report["total_rows"],
            successful_rows=len(valid_rows),
            failed_rows=report["error_count"],
        )
        db.add(batch)
        db.flush()

        created_jobs: List[VideoJob] = []
        for row in valid_rows:
            job = VideoJob(
                account_id=account_id,
                batch_id=batch.id,
                filename=row["filename"],
                source=row["source"],
                source_reference=row["source_reference"],
                caption=row["caption"],
                hashtags=row["hashtags"],
                sequence_number=row["sequence_number"],
                status=JobStatus.PENDING.value,
            )
            db.add(job)
            created_jobs.append(job)

        db.add(
            PublishingLog(
                account_id=account_id,
                action="CSV_IMPORT",
                result="SUCCESS" if valid_rows else "NO_VALID_ROWS",
                error_message=f"Imported {len(valid_rows)}/{report['total_rows']} videos from {csv_filename}",
            )
        )
        db.commit()

        scheduled_count = self.queue_service.assign_schedules_for_account(db, account_id)
        logger.info(
            f"Imported CSV '{csv_filename}' for account {account_id}: "
            f"{len(valid_rows)} queued, {report['error_count']} rejected, {scheduled_count} scheduled."
        )

        return {
            "batch_id": batch.id,
            "account_id": account_id,
            "total_rows": report["total_rows"],
            "successful_rows": len(valid_rows),
            "failed_rows": report["error_count"],
            "scheduled_count": scheduled_count,
            "errors": report["errors"],
        }
