from __future__ import annotations

import re
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    PdfReader = None


def clean_resume_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in (text or "").splitlines()]
    return "\n".join(line for line in lines if line).strip()


def extract_pdf_text(file_obj) -> str:
    if PdfReader is None:
        return ""
    data = file_obj.read() if hasattr(file_obj, "read") else file_obj
    reader = PdfReader(BytesIO(data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return clean_resume_text(text)


def extract_docx_text(file_obj) -> str:
    data = file_obj.read() if hasattr(file_obj, "read") else file_obj
    try:
        with ZipFile(BytesIO(data)) as archive:
            xml = archive.read("word/document.xml")
        root = ElementTree.fromstring(xml)
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs = []
        for paragraph in root.iter(f"{namespace}p"):
            text = "".join(node.text or "" for node in paragraph.iter(f"{namespace}t"))
            if text.strip():
                paragraphs.append(text)
        return clean_resume_text("\n".join(paragraphs))
    except Exception:
        return ""


def parse_resume(uploaded_file=None, pasted_text: str = "") -> str:
    if uploaded_file is not None:
        name = str(getattr(uploaded_file, "name", "")).lower()
        text = extract_docx_text(uploaded_file) if name.endswith(".docx") else extract_pdf_text(uploaded_file)
        if text:
            return text
    return clean_resume_text(pasted_text)
