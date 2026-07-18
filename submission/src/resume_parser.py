from __future__ import annotations

import re
from io import BytesIO

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    PdfReader = None


def clean_resume_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def extract_pdf_text(file_obj) -> str:
    if PdfReader is None:
        return ""
    data = file_obj.read() if hasattr(file_obj, "read") else file_obj
    reader = PdfReader(BytesIO(data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return clean_resume_text(text)


def parse_resume(uploaded_file=None, pasted_text: str = "") -> str:
    if uploaded_file is not None:
        text = extract_pdf_text(uploaded_file)
        if text:
            return text
    return clean_resume_text(pasted_text)
