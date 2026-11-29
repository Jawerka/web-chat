"""
Извлечение текста из документов и изображений (OCR опционально).

PDF — PyMuPDF; DOCX — python-docx; TXT/CSV — utf-8 с fallback.
"""

from __future__ import annotations

import logging
import time
import zipfile
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

_TESSERACT_AVAILABLE: bool | None = None


def _check_extraction_deadline(deadline: float) -> None:
    if time.monotonic() > deadline:
        raise TimeoutError(
            f"Извлечение текста превысило {settings.extract_timeout_sec} с",
        )


def truncate_text(text: str, max_chars: int) -> str:
    """
    Обрезать текст с суффиксом о полном размере.

    Args:
        text: Исходный текст.
        max_chars: Максимум символов в результате.

    Returns:
        Обрезанный или исходный текст.
    """
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}\n\n… (обрезано, всего {len(text)} символов)"


def _read_text_file(path: Path) -> str:
    """Прочитать TXT/CSV с utf-8 и fallback кодировками."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_pdf(path: Path) -> str:
    import fitz

    size_limit = max(1, int(settings.max_pdf_bytes))
    if path.stat().st_size > size_limit:
        raise ValueError(f"PDF превышает лимит размера {size_limit} байт")
    max_pages = settings.max_pdf_pages
    deadline = time.monotonic() + max(1, int(settings.extract_timeout_sec))
    parts: list[str] = []
    with fitz.open(path) as doc:
        if doc.page_count > max_pages:
            raise ValueError(
                f"PDF содержит {doc.page_count} страниц, лимит {max_pages}",
            )
        for page in doc:
            _check_extraction_deadline(deadline)
            parts.append(page.get_text())
            _check_extraction_deadline(deadline)
    return "\n".join(parts).strip()


def _extract_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    max_entries = max(1, int(settings.max_docx_entries))
    max_uncompressed = max(1, int(settings.max_docx_uncompressed_bytes))
    max_ratio = max(1, int(settings.max_docx_compression_ratio))
    deadline = time.monotonic() + max(1, int(settings.extract_timeout_sec))
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > max_entries:
                raise ValueError(f"DOCX содержит слишком много ZIP-элементов (лимит {max_entries})")
            total_uncompressed = sum(item.file_size for item in entries)
            if total_uncompressed > max_uncompressed:
                raise ValueError(
                    f"DOCX превышает лимит распакованного размера {max_uncompressed} байт",
                )
            for item in entries:
                if item.file_size and item.compress_size == 0:
                    raise ValueError("DOCX содержит некорректный сжатый элемент")
                if item.compress_size and item.file_size / item.compress_size > max_ratio:
                    raise ValueError(
                        f"DOCX превышает лимит коэффициента сжатия {max_ratio}:1",
                    )
    except zipfile.BadZipFile as exc:
        raise ValueError("Файл DOCX имеет некорректный ZIP-контейнер") from exc

    doc = Document(str(path))
    _check_extraction_deadline(deadline)
    parts: list[str] = []
    table_number = 0
    for child in doc.element.body.iterchildren():
        _check_extraction_deadline(deadline)
        if child.tag.endswith("}p"):
            paragraph = Paragraph(child, doc).text.strip()
            if paragraph:
                parts.append(paragraph)
        elif child.tag.endswith("}tbl"):
            table_number += 1
            table = Table(child, doc)
            for row_number, row in enumerate(table.rows, start=1):
                cells = [
                    " ".join(cell.text.split())
                    for cell in row.cells
                ]
                if any(cells):
                    labelled = " | ".join(
                        f"{index}={value}" for index, value in enumerate(cells, start=1)
                    )
                    parts.append(
                        f"Таблица {table_number}, строка {row_number}: {labelled}"
                    )
    return "\n".join(parts).strip()


def _extract_image_ocr(path: Path) -> str:
    """OCR через pytesseract, если установлен tesseract в системе."""
    global _TESSERACT_AVAILABLE
    if _TESSERACT_AVAILABLE is False:
        return ""
    try:
        import pytesseract
        from PIL import Image

        _TESSERACT_AVAILABLE = True
        with Image.open(path) as img:
            return pytesseract.image_to_string(img, lang="rus+eng").strip()
    except ImportError:
        _TESSERACT_AVAILABLE = False
        logger.debug("pytesseract не установлен — OCR пропущен")
        return ""
    except OSError as exc:
        _TESSERACT_AVAILABLE = False
        logger.warning("OCR недоступен: %s", exc)
        return ""


def extract_text_from_file(path: Path, mime_type: str) -> str:
    """
    Извлечь текст из файла по MIME-типу (синхронно, для asyncio.to_thread).

    Raises:
        ValueError: Неподдерживаемый тип или пустой результат.
    """
    if not path.is_file():
        raise ValueError(f"Файл не найден: {path}")

    mime = mime_type.lower()
    text = ""

    if mime == "application/pdf":
        text = _extract_pdf(path)
    elif mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        text = _extract_docx(path)
    elif mime in ("text/plain", "text/csv"):
        text = _read_text_file(path)
    elif mime.startswith("image/"):
        text = _extract_image_ocr(path)
        if not text:
            raise ValueError(
                "Для изображения текст не извлечён (OCR недоступен или пустой результат)"
            )
    else:
        raise ValueError(f"Извлечение текста не поддерживается для MIME: {mime_type}")

    text = text.strip()
    if not text:
        raise ValueError("Документ не содержит извлекаемого текста")
    return text
