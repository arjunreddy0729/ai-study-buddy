from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_owned_document
from app.models import Document, User
from app.schemas import DocumentOut
from app.services.ingest import ingest_document
from app.services.quota import enforce_quota

router = APIRouter(prefix="/api/documents", tags=["documents"])
settings = get_settings()

ALLOWED_SUFFIXES = (".pdf", ".txt", ".md")


@router.get("", response_model=list[DocumentOut])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(Document)
            .where(Document.user_id == user.id)
            .order_by(Document.created_at.desc())
        )
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or "upload"
    if not filename.lower().endswith(ALLOWED_SUFFIXES):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Upload a {', '.join(ALLOWED_SUFFIXES)} file",
        )

    enforce_quota(db, user.id)

    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That file is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"Files must be under {settings.max_upload_mb} MB",
        )

    document = Document(
        user_id=user.id,
        title=filename.rsplit(".", 1)[0][:300],
        source_filename=filename[:300],
        status="processing",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    return ingest_document(db, document, data, filename)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document: Document = Depends(get_owned_document)):
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document: Document = Depends(get_owned_document), db: Session = Depends(get_db)
):
    db.delete(document)
    db.commit()
