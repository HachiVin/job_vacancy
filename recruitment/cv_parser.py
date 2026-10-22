"""PDF CV -> plain text (pdfplumber)."""

from __future__ import annotations

import io
import re

import pdfplumber
from pdfminer.pdfparser import PDFSyntaxError
from pdfplumber.utils.exceptions import PdfminerException


class CVReadError(Exception):
    """The file is not a readable PDF, or it contains no extractable text."""


def extract_text(data: bytes) -> str:
    """Return the text of every page, joined by newlines."""
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
    except (PdfminerException, PDFSyntaxError, ValueError, KeyError, TypeError) as exc:
        raise CVReadError("File bukan PDF yang valid atau rusak.") from exc
    text = "\n".join(pages).strip()
    if not text:
        raise CVReadError("Tidak ada teks yang bisa dibaca (kemungkinan CV hasil scan/gambar).")
    return text


def normalize_text(text: str) -> str:
    """Lower-case and collapse whitespace (case folding before keyword matching)."""
    return re.sub(r"\s+", " ", text).strip().lower()
