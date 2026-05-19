from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import List


@dataclass
class ExtractionResult:
    text: str
    method: str
    warnings: List[str] = field(default_factory=list)


class DocumentExtractor:
    """Extract text from PDF documents using a layered fallback chain."""

    def is_pdf(self, filename: str | None, content: bytes) -> bool:
        has_pdf_extension = bool(filename and filename.lower().endswith(".pdf"))
        has_pdf_magic = content.startswith(b"%PDF")
        return has_pdf_extension and has_pdf_magic

    def extract_pdf_text(self, content: bytes) -> ExtractionResult:
        warnings: List[str] = []

        text = self._extract_with_pdfplumber(content, warnings)
        if self._has_text(text):
            return ExtractionResult(text=text, method="pdfplumber", warnings=warnings)

        text = self._extract_with_pymupdf(content, warnings)
        if self._has_text(text):
            return ExtractionResult(text=text, method="pymupdf", warnings=warnings)

        text = self._extract_with_tesseract(content, warnings)
        if self._has_text(text):
            return ExtractionResult(text=text, method="tesseract", warnings=warnings)

        text = self._extract_with_easyocr(content, warnings)
        if self._has_text(text):
            return ExtractionResult(text=text, method="easyocr", warnings=warnings)

        return ExtractionResult(text="", method="none", warnings=warnings)

    @staticmethod
    def _has_text(text: str) -> bool:
        return len(text.strip()) >= 20

    def _extract_with_pdfplumber(self, content: bytes, warnings: List[str]) -> str:
        try:
            import pdfplumber

            chunks: List[str] = []
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                for page in pdf.pages:
                    chunks.append(page.extract_text() or "")
            return "\n".join(chunks).strip()
        except Exception as exc:  # pragma: no cover - depends on optional OCR stack
            warnings.append(f"pdfplumber failed: {exc}")
            return ""

    def _extract_with_pymupdf(self, content: bytes, warnings: List[str]) -> str:
        try:
            import fitz

            chunks: List[str] = []
            with fitz.open(stream=content, filetype="pdf") as pdf:
                for page in pdf:
                    chunks.append(page.get_text("text") or "")
            return "\n".join(chunks).strip()
        except Exception as exc:  # pragma: no cover - depends on optional OCR stack
            warnings.append(f"PyMuPDF failed: {exc}")
            return ""

    def _render_pages(self, content: bytes, warnings: List[str]):
        try:
            import fitz
            from PIL import Image

            images = []
            with fitz.open(stream=content, filetype="pdf") as pdf:
                for page in pdf:
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    image = Image.open(io.BytesIO(pix.tobytes("png")))
                    images.append(image)
            return images
        except Exception as exc:  # pragma: no cover - depends on optional OCR stack
            warnings.append(f"PDF rendering failed: {exc}")
            return []

    def _extract_with_tesseract(self, content: bytes, warnings: List[str]) -> str:
        try:
            import pytesseract

            chunks: List[str] = []
            for image in self._render_pages(content, warnings):
                chunks.append(pytesseract.image_to_string(image, lang="hye+rus+eng") or "")
            return "\n".join(chunks).strip()
        except Exception as exc:  # pragma: no cover - depends on optional OCR stack
            warnings.append(f"Tesseract failed: {exc}")
            return ""

    def _extract_with_easyocr(self, content: bytes, warnings: List[str]) -> str:
        try:
            import easyocr
            import numpy as np

            reader = easyocr.Reader(["hy", "ru", "en"], gpu=False)
            chunks: List[str] = []
            for image in self._render_pages(content, warnings):
                result = reader.readtext(np.array(image), detail=0, paragraph=True)
                chunks.extend(result)
            return "\n".join(chunks).strip()
        except Exception as exc:  # pragma: no cover - depends on optional OCR stack
            warnings.append(f"EasyOCR failed: {exc}")
            return ""
