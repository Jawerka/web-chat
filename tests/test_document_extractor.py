"""Тесты извлечения текста из документов (этап 6)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from app.config import settings
from app.integrations.document_extractor import extract_text_from_file, truncate_text


def test_truncate_text_adds_suffix() -> None:
    """Обрезка добавляет суффикс с полным размером."""
    long_text = "а" * 100
    result = truncate_text(long_text, 50)
    assert len(result) > 50
    assert "обрезано" in result
    assert "100 символов" in result


def test_truncate_text_unchanged_when_short() -> None:
    assert truncate_text("короткий", 100) == "короткий"


def test_extract_txt(tmp_path: Path) -> None:
    """TXT извлекается полностью."""
    path = tmp_path / "note.txt"
    path.write_text("Привет, документ!", encoding="utf-8")
    text = extract_text_from_file(path, "text/plain")
    assert "Привет" in text


def test_extract_txt_with_utf8_bom_does_not_keep_bom(tmp_path: Path) -> None:
    path = tmp_path / "bom.txt"
    path.write_bytes("\ufeffСтрока с BOM".encode("utf-8"))
    assert extract_text_from_file(path, "text/plain") == "Строка с BOM"


def test_extract_pdf(tmp_path: Path) -> None:
    """PDF через PyMuPDF."""
    import fitz

    path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Текст в PDF для теста")
    doc.save(path)
    doc.close()

    text = extract_text_from_file(path, "application/pdf")
    assert "PDF" in text or "теста" in text


def test_extract_docx_paragraphs_and_table_cells_in_document_order(tmp_path: Path) -> None:
    from docx import Document

    path = tmp_path / "with-table.docx"
    doc = Document()
    doc.add_paragraph("До таблицы")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Имя"
    table.cell(0, 1).text = "Значение"
    table.cell(1, 0).text = "Температура"
    table.cell(1, 1).text = "18 C"
    doc.add_paragraph("После таблицы")
    doc.save(path)

    text = extract_text_from_file(
        path,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert text.index("До таблицы") < text.index("Таблица 1, строка 1")
    assert text.index("Таблица 1, строка 2") < text.index("После таблицы")
    assert "1=Имя | 2=Значение" in text
    assert "1=Температура | 2=18 C" in text


def test_extract_docx_rejects_excessive_uncompressed_size(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.integrations import document_extractor as extractor

    path = tmp_path / "oversized.docx"
    path.write_bytes(b"zip placeholder")
    entry = zipfile.ZipInfo("word/document.xml")
    entry.file_size = 1024
    entry.compress_size = 10

    class FakeArchive:
        def __enter__(self) -> FakeArchive:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def infolist(self) -> list[zipfile.ZipInfo]:
            return [entry]

    monkeypatch.setattr(extractor.zipfile, "ZipFile", lambda _path: FakeArchive())
    monkeypatch.setattr(settings, "max_docx_uncompressed_bytes", 100)

    with pytest.raises(ValueError, match="распакованного размера"):
        extract_text_from_file(
            path,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


def test_extract_pdf_rejects_oversized_file_before_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "oversized.pdf"
    path.write_bytes(b"not parsed")
    monkeypatch.setattr(settings, "max_pdf_bytes", 4)

    with pytest.raises(ValueError, match="лимит размера"):
        extract_text_from_file(path, "application/pdf")
