"""Upload an existing CV (FR-10, UC-08).

A student uploads one PDF, which replaces any earlier one. The student can open or remove it, and the
employers the student applied to can open it from their applicant list. Nobody else can: the file is
never public and is not part of the public portfolio.
"""
import os
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, undefer

from ..db import get_db
from ..deps import get_current_user, require_student
from ..models import Application, UploadedCv, User
from ..schemas import UploadedCvOut

router = APIRouter(tags=["CV upload"])

MAX_BYTES = 5 * 1024 * 1024  # NFR-S11
PDF_MAGIC = b"%PDF-"


def cv_info(db: Session, student_id: int) -> UploadedCvOut | None:
    cv = db.get(UploadedCv, student_id)
    return UploadedCvOut(filename=cv.filename, size=cv.size, uploaded_at=cv.uploaded_at) if cv else None


def _clean_name(name: str | None) -> str:
    base = os.path.basename((name or "").replace("\\", "/")).strip()
    base = re.sub(r"[\x00-\x1f\"]", "", base)[:180] or "CV"
    return base if base.lower().endswith(".pdf") else f"{base}.pdf"


def _file(cv: UploadedCv) -> Response:
    ascii_name = cv.filename.encode("ascii", "replace").decode().replace("?", "_")
    return Response(
        cv.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(cv.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.put("/students/me/cv", response_model=UploadedCvOut)
async def upload_cv(file: UploadFile = File(...), user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-10: PDF only, at most 5 MB; replaces the earlier file."""
    data = await file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "The file is empty")
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "The file is larger than 5 MB")
    if not data.startswith(PDF_MAGIC):
        raise HTTPException(400, "Only PDF files can be uploaded")
    cv = db.get(UploadedCv, user.id)
    if cv is None:
        cv = UploadedCv(student_id=user.id)
        db.add(cv)
    cv.filename, cv.size, cv.content = _clean_name(file.filename), len(data), data
    cv.uploaded_at = func.now()
    db.commit()
    db.refresh(cv)
    return UploadedCvOut(filename=cv.filename, size=cv.size, uploaded_at=cv.uploaded_at)


@router.get("/students/me/cv")
def my_cv(user: User = Depends(require_student), db: Session = Depends(get_db)):
    cv = db.scalar(select(UploadedCv).where(UploadedCv.student_id == user.id).options(undefer(UploadedCv.content)))
    if cv is None:
        raise HTTPException(404, "No CV uploaded")
    return _file(cv)


@router.delete("/students/me/cv", status_code=204)
def remove_cv(user: User = Depends(require_student), db: Session = Depends(get_db)):
    cv = db.get(UploadedCv, user.id)
    if cv is None:
        raise HTTPException(404, "No CV uploaded")
    db.delete(cv)
    db.commit()


@router.get("/applications/{application_id}/cv")
def applicant_cv(application_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The CV of an applicant, for the employer who owns the listing (and the student themself)."""
    a = db.scalar(select(Application).where(Application.id == application_id).options(joinedload(Application.opportunity)))
    if a is None or user.id not in (a.student_id, a.opportunity.employer_id):
        raise HTTPException(404, "Application not found")
    cv = db.scalar(select(UploadedCv).where(UploadedCv.student_id == a.student_id).options(undefer(UploadedCv.content)))
    if cv is None:
        raise HTTPException(404, "This applicant has not uploaded a CV")
    return _file(cv)
