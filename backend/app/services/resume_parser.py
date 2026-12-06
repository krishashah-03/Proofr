"""CV (PDF or DOCX) -> structured profile."""

import re
from pathlib import Path
from typing import Any, Dict

from app.services.extractor import extract_contact, extract_resume_profile, split_sections

SUPPORTED = {".pdf", ".docx"}


def extract_text_from_pdf(path: Path) -> str:
    import pdfplumber

    pages = []
    try:
        with pdfplumber.open(path) as pdf:
            if not pdf.pages:
                raise ValueError("The uploaded PDF contains no pages.")
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Unable to read PDF: {exc}") from exc
    return "\n".join(pages).strip()


def extract_text_from_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    return "\n".join(p.text for p in document.paragraphs).strip()


def extract_text(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Resume not found: {file_path}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError("Only PDF and DOCX resumes are supported.")
    text = extract_text_from_pdf(path) if suffix == ".pdf" else extract_text_from_docx(path)
    if not text:
        raise ValueError("No readable text found. The file may be scanned or image-based.")
    return text


def parse_resume_text(text: str) -> Dict[str, Any]:
    name, email = extract_contact(text)
    summary = re.sub(r"\s+", " ", split_sections(text).get("other", ""))[:600]
    profile = extract_resume_profile(text)
    return {
        "name": name,
        "email": email,
        "summary": summary,
        "extracted_text": text,
        **profile,
    }


def parse_resume(file_path: str) -> Dict[str, Any]:
    return parse_resume_text(extract_text(file_path))
