"""PDF parsing and text extraction module."""

from __future__ import annotations
import io
from pathlib import Path
from loguru import logger

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    from PIL import Image
    import pytesseract
except ImportError:
    pytesseract = None


class PDFParser:
    """Extracts text from PDF documents using pdfplumber with OCR fallback."""

    def __init__(self, tesseract_path: str | None = None):
        if tesseract_path and pytesseract:
            pytesseract.pytesseract.tesseract_cmd = tesseract_path

    def extract_text(self, file_path: str | Path = None, file_bytes: bytes = None) -> dict:
        """Extract text from a PDF file or bytes.

        Returns dict with keys: text, pages, metadata
        """
        if file_bytes:
            return self._extract_from_bytes(file_bytes)
        if file_path:
            with open(file_path, "rb") as f:
                return self._extract_from_bytes(f.read())
        raise ValueError("Provide either file_path or file_bytes")

    def _extract_from_bytes(self, data: bytes) -> dict:
        pages_text = []
        metadata = {}
        total_pages = 0

        if pdfplumber is None:
            logger.warning("pdfplumber not installed, returning empty extraction")
            return {"text": "", "pages": 0, "pages_text": [], "metadata": {}}

        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                total_pages = len(pdf.pages)
                metadata = pdf.metadata or {}

                for i, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""

                    # If text extraction yields little content, try OCR
                    if len(text.strip()) < 50 and pytesseract:
                        logger.info(f"Page {i+1}: low text, attempting OCR")
                        text = self._ocr_page(page) or text

                    pages_text.append(text)

                    # Extract tables if present
                    tables = page.extract_tables()
                    if tables:
                        for table in tables:
                            table_text = self._table_to_text(table)
                            pages_text[-1] += "\n" + table_text

        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            return {"text": "", "pages": 0, "pages_text": [], "metadata": {}}

        full_text = "\n\n".join(pages_text)
        return {
            "text": full_text,
            "pages": total_pages,
            "pages_text": pages_text,
            "metadata": metadata,
        }

    def _ocr_page(self, page) -> str | None:
        """OCR a page using pytesseract."""
        if not pytesseract:
            return None
        try:
            img = page.to_image(resolution=300)
            pil_img = img.original
            text = pytesseract.image_to_string(pil_img)
            return text
        except Exception as e:
            logger.warning(f"OCR failed: {e}")
            return None

    def _table_to_text(self, table: list[list]) -> str:
        """Convert extracted table to readable text."""
        rows = []
        for row in table:
            cells = [str(c).strip() if c else "" for c in row]
            rows.append(" | ".join(cells))
        return "\n".join(rows)

    def extract_text_from_image(self, image_path: str | Path) -> str:
        """Extract text from an image file using OCR."""
        if not pytesseract:
            logger.warning("pytesseract not installed")
            return ""
        try:
            img = Image.open(image_path)
            return pytesseract.image_to_string(img)
        except Exception as e:
            logger.error(f"Image OCR failed: {e}")
            return ""
