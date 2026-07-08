"""Extract plain text from uploaded documents."""

from __future__ import annotations

import csv
import io
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_text(content: bytes, filename: str, mime_type: str = "") -> str:
    name = filename.lower()
    mime = (mime_type or "").lower()

    if name.endswith((".txt", ".md")) or mime.startswith("text/"):
        return _decode_text(content)

    if name.endswith(".csv") or "csv" in mime:
        return _extract_csv(content)

    if name.endswith(".pdf") or mime == "application/pdf":
        return _extract_pdf(content)

    if name.endswith(".docx") or "wordprocessingml" in mime:
        return _extract_docx(content)

    if name.endswith(".doc"):
        return _decode_text(content)

    return _decode_text(content)


def _decode_text(content: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _extract_csv(content: bytes) -> str:
    text = _decode_text(content)
    reader = csv.reader(io.StringIO(text))
    rows = [" | ".join(cell.strip() for cell in row if cell.strip()) for row in reader]
    return "\n".join(r for r in rows if r)


def _extract_pdf(content: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        parts: list[str] = []
        for page in reader.pages[:200]:
            parts.append(page.extract_text() or "")
        return "\n\n".join(p.strip() for p in parts if p.strip())
    except ImportError:
        logger.warning("pypdf not installed — PDF text extraction unavailable")
        return ""
    except Exception as exc:
        logger.warning("PDF extraction failed: %s", exc)
        return ""


def _extract_docx(content: bytes) -> str:
    try:
        from docx import Document

        doc = Document(io.BytesIO(content))
        return "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
    except ImportError:
        logger.warning("python-docx not installed — DOCX extraction unavailable")
        return ""
    except Exception as exc:
        logger.warning("DOCX extraction failed: %s", exc)
        return ""


def guess_source_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    mapping = {
        ".pdf": "pdf",
        ".doc": "doc",
        ".docx": "doc",
        ".csv": "spreadsheet",
        ".xlsx": "spreadsheet",
        ".xls": "spreadsheet",
        ".txt": "text",
        ".md": "text",
    }
    return mapping.get(ext, "document")
