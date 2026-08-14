"""
ORM-модели SQLAlchemy 2.0 (async).

Preset, Conversation, Message — см. раздел 1.6 HANDBOOK.md.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utc_now() -> datetime:
    """Текущее время UTC для default в Python."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Базовый класс декларативных моделей."""


def _str_enum(enum_cls: type[enum.StrEnum]) -> Enum:
    """StrEnum для Postgres: в БД хранятся .value (user), не имена (USER)."""
    return Enum(
        enum_cls,
        values_callable=lambda members: [m.value for m in members],
    )


class MessageRole(enum.StrEnum):
    """Роль сообщения в диалоге."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class UserRole(enum.StrEnum):
    """Роль пользователя (P2.2 auth)."""

    ADMIN = "admin"
    USER = "user"


class GalleryKind(enum.StrEnum):
    """Разделение MediaAsset: галерея генераций, загрузок или вложение чата."""

    GENERATION = "generation"
    UPLOAD = "upload"
    CHAT = "chat"


class PromptMacroCategory(enum.StrEnum):
    """Категория быстрого промпта (@alias)."""

    CHARACTER = "character"
    ENVIRONMENT = "environment"
    SITUATION = "situation"
    OTHER = "other"


class User(Base):
    """Пользователь (логин, роль, изоляция бесед)."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    login: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(16),
        default=UserRole.USER.value,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    media_token: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True,
        comment="Ключ шифрования галереи загрузок (32 байта)",
    )
    media_token_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    conversations: Mapped[list[Conversation]] = relationship(back_populates="owner")


class Preset(Base):
    """Системный промпт и метаданные пресета."""

    __tablename__ = "presets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    conversations: Mapped[list[Conversation]] = relationship(back_populates="preset")


class Conversation(Base):
    """Беседа пользователя."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    preset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("presets.id"),
        nullable=False,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    composer_draft_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Черновик composer (внешняя галерея / from-image), очищается после send",
    )

    preset: Mapped[Preset] = relationship(back_populates="conversations")
    owner: Mapped[User | None] = relationship(back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )


class Message(Base):
    """Сообщение в беседе (история чата)."""

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[MessageRole] = mapped_column(_str_enum(MessageRole), nullable=False)
    content_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class MediaAsset(Base):
    """Изображение в БД (загрузка пользователя, SD, импорт по URL)."""

    __tablename__ = "media_assets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    thumb_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    llm_data: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True,
        comment="Кэш JPEG для GET /media/asset/{id}/llm (vision)",
    )
    original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    gallery_kind: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        index=True,
        comment="generation | upload | chat",
    )
    encryption_version: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        server_default="0",
    )
    sd_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    sd_negative: Mapped[str | None] = mapped_column(Text, nullable=True)
    sd_params: Mapped[str | None] = mapped_column(Text, nullable=True)
    sd_meta_extracted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    gallery_sort_order: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="Пользовательский порядок в галерее загрузок",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )


class MediaFavorite(Base):
    """Избранное для изображений галереи (DB asset или disk file)."""

    __tablename__ = "media_favorites"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    media_source: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    media_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )


class PromptMacro(Base):
    """Быстрый промпт: @alias в чате → полный текст для LLM."""

    __tablename__ = "prompt_macros"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    category: Mapped[PromptMacroCategory] = mapped_column(
        _str_enum(PromptMacroCategory),
        nullable=False,
        index=True,
    )
    alias: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    # Ф2: вектор для semantic search (offline reindex, не в hot path @alias)
    embedding_json: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)


class Attachment(Base):
    """Вложение пользователя (изображения в БД, документы — на диске)."""

    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    document_chunks: Mapped[list[DocumentChunk]] = relationship(
        back_populates="attachment",
        cascade="all, delete-orphan",
    )


class DocumentChunk(Base):
    """Фрагмент extracted_text вложения для semantic RAG (P2.3)."""

    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    attachment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("attachments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_json: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    attachment: Mapped[Attachment] = relationship(back_populates="document_chunks")


class SubagentRole(enum.StrEnum):
    """Роль изолированного исполнителя."""

    IMAGE = "image"
    DOCUMENT = "document"
    WEB = "web"
    GENERAL = "general"


class SubagentRunStatus(enum.StrEnum):
    """Статус запуска субагента."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class SubagentRun(Base):
    """Учётный запуск субагента или специалиста в ходе беседы."""

    __tablename__ = "subagent_runs"
    __table_args__ = (
        Index(
            "ix_subagent_runs_conversation_source",
            "conversation_id",
            "source_user_message_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_user_message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=False,
    )
    parent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("subagent_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    depth: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    trace_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
