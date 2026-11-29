"""
Загрузка файлов пользователя (multipart).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import AttachmentOut, UploadResponse
from app.config import settings
from app.db.repositories import AttachmentRepository
from app.db.session import get_db
from app.services.attachment_service import AttachmentService, UploadValidationError
from app.services.conversation_access import get_accessible_conversation
from app.services.gallery_owner import assert_gallery_media_access
from app.services.media_service import MediaService
from app.services.request_user import RequestUser, get_request_user
from app.services.user_quotas import ensure_can_upload

router = APIRouter(prefix="/upload", tags=["upload"])


class AttachMediaAssetRequest(BaseModel):
    asset_id: uuid.UUID
    conversation_id: uuid.UUID
    draft_id: str | None = None
    original_name: str | None = None


@router.post("/from-asset", response_model=UploadResponse)
async def attach_media_asset(
    body: AttachMediaAssetRequest,
    db: AsyncSession = Depends(get_db),
    user: RequestUser | None = Depends(get_request_user),
) -> UploadResponse:
    """Прикрепить изображение из галереи к черновику без копирования BLOB."""
    if await get_accessible_conversation(db, body.conversation_id, user) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Беседа не найдена")

    asset = await MediaService(db).get_asset(body.asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Изображение не найдено")
    try:
        await assert_gallery_media_access(db, asset, user)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Изображение не найдено",
        ) from exc

    attachments = AttachmentRepository(db)
    pending = await attachments.list_pending_for_conversation(body.conversation_id, body.draft_id)
    if len(pending) >= settings.max_files_per_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Слишком много файлов (максимум {settings.max_files_per_message})",
        )
    await ensure_can_upload(db, user, new_files=1)

    service = AttachmentService(db)
    try:
        attachment = await service.create_from_media_asset(
            asset=asset,
            conversation_id=body.conversation_id,
            original_name=body.original_name or asset.original_name,
            draft_id=body.draft_id,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return UploadResponse(
        attachments=[
            AttachmentOut(
                id=attachment.id,
                original_name=attachment.original_name,
                mime_type=attachment.mime_type,
                size_bytes=attachment.size_bytes,
                preview_url=service.preview_url(attachment),
            )
        ]
    )


@router.post("", response_model=UploadResponse)
async def upload_files(
    files: list[UploadFile] = File(..., description="Один или несколько файлов"),
    conversation_id: uuid.UUID | None = Form(None),
    draft_id: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    user: RequestUser | None = Depends(get_request_user),
) -> UploadResponse:
    """
    Загрузить файлы на сервер.

    Поле формы: files (несколько файлов с тем же именем).
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не переданы файлы",
        )
    if len(files) > settings.max_files_per_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Слишком много файлов (максимум {settings.max_files_per_message})",
        )

    if conversation_id is not None:
        if await get_accessible_conversation(db, conversation_id, user) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Беседа не найдена",
            )

    await ensure_can_upload(db, user, new_files=len(files))

    service = AttachmentService(db)
    results: list[AttachmentOut] = []

    for upload in files:
        try:
            attachment = await service.register_upload(
                upload,
                conversation_id=conversation_id,
                draft_id=draft_id,
            )
        except UploadValidationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=exc.message,
            ) from exc

        results.append(
            AttachmentOut(
                id=attachment.id,
                original_name=attachment.original_name,
                mime_type=attachment.mime_type,
                size_bytes=attachment.size_bytes,
                preview_url=service.preview_url(attachment),
            )
        )

    return UploadResponse(attachments=results)
