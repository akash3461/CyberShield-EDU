from fastapi import APIRouter, HTTPException, Request, Depends, UploadFile, File, Form
from typing import Optional
from sqlalchemy.orm import Session
import os
import shutil
from datetime import datetime
from app.database import get_db
from app.models.schema import ScamReport
from app.utils.logger import logger
from app.utils.limiter import limiter

import uuid
from pathlib import Path

router = APIRouter()

# Ensure uploads directory exists
UPLOAD_DIR = "uploads/reports"
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EVIDENCE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_EVIDENCE_SIZE = 5 * 1024 * 1024  # 5 MB limit

@router.post("/reports")
@limiter.limit("3/minute")
async def report_scam(
    request: Request,
    company_name: str = Form(...),
    description: str = Form(...),
    is_anonymous: bool = Form(True),
    evidence: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    logger.info(f"Received scam report for company: {company_name}")
    
    evidence_path = None
    if evidence and evidence.filename:
        # Validate file extension
        ext = Path(evidence.filename).suffix.lower()
        if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported evidence file format. Allowed: {', '.join(sorted(ALLOWED_EVIDENCE_EXTENSIONS))}"
            )

        # Enforce size limit by reading up to limit + 1 byte
        content = await evidence.read(MAX_EVIDENCE_SIZE + 1)
        if len(content) > MAX_EVIDENCE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"Evidence file size exceeds maximum permitted limit ({MAX_EVIDENCE_SIZE // (1024*1024)} MB)"
            )

        # Generate unique, path-traversal-safe filename
        safe_base = Path(evidence.filename).name.replace(' ', '_')
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{uuid.uuid4().hex[:8]}_{safe_base}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        
        try:
            with open(filepath, "wb") as buffer:
                buffer.write(content)
            evidence_path = filepath
            logger.info(f"Evidence uploaded safely to {evidence_path}")
        except Exception as e:
            logger.error(f"File upload failed: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to upload evidence file")

    try:
        new_report = ScamReport(
            company_name=company_name,
            description=description,
            is_anonymous=is_anonymous,
            evidence_path=evidence_path,
            status="pending"
        )
        db.add(new_report)
        db.commit()
        db.refresh(new_report)
        
        return {
            "status": "success",
            "message": "Scam report submitted successfully",
            "report_id": new_report.id
        }
    except Exception as e:
        logger.error(f"Database save failed: {str(e)}")
        # If DB fails but file was uploaded, we might want to clean up the file
        if evidence_path and os.path.exists(evidence_path):
            os.remove(evidence_path)
        raise HTTPException(status_code=500, detail="Failed to save scam report")
        
@router.get("/recent")
async def get_recent_reports(db: Session = Depends(get_db)):
    """Fetch recent scam reports for the ticker."""
    reports = db.query(ScamReport).order_by(ScamReport.id.desc()).limit(5).all()
    return [{"company_name": r.company_name, "description": r.description} for r in reports]

