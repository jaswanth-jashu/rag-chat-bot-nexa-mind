import os
from typing import List, Dict, Any
from pypdf import PdfReader
import docx


def parse_pdf(file_path: str) -> str:
    """
    Extracts full text from PDF documents using pypdf.
    """
    pages = parse_pdf_pages(file_path)
    return "\n".join([p["text"] for p in pages])


def parse_pdf_pages(file_path: str) -> List[Dict[str, Any]]:
    """
    Extracts text per page from PDF documents.
    Returns list of {"page_number": int, "text": str}.
    """
    reader = PdfReader(file_path)
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = page.extract_text() or ""
        pages.append({
            "page_number": idx,
            "text": extracted
        })
    return pages


def parse_docx(file_path: str) -> str:
    """
    Extracts text from Word documents (.docx) using python-docx.
    """
    doc = docx.Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n\n".join(paragraphs)


def parse_txt(file_path: str) -> str:
    """
    Extracts text from plain text files (.txt).
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def parse_md(file_path: str) -> str:
    """
    Extracts text from Markdown files (.md).
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


SUPPORTED_PARSERS = {
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".txt": parse_txt,
    ".md": parse_md,
}


def parse_document(file_path: str) -> str:
    """
    Detects file extension and dispatches to the appropriate parser.
    Raises FileNotFoundError if file missing or ValueError if file extension unsupported.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext not in SUPPORTED_PARSERS:
        raise ValueError(f"Unsupported document type: {ext}")

    parser_func = SUPPORTED_PARSERS[ext]
    extracted_text = parser_func(file_path)

    if not extracted_text or not extracted_text.strip():
        raise ValueError(f"No readable text could be extracted from {file_path}")

    return extracted_text


def parse_document_pages(file_path: str) -> List[Dict[str, Any]]:
    """
    Parses document returning structured page objects.
    Returns list of {"page_number": int, "text": str}.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext not in SUPPORTED_PARSERS:
        raise ValueError(f"Unsupported document type: {ext}")

    if ext == ".pdf":
        pages = parse_pdf_pages(file_path)
    else:
        full_text = parse_document(file_path)
        pages = [{"page_number": 0, "text": full_text}]

    valid_pages = [p for p in pages if p["text"] and p["text"].strip()]
    if not valid_pages:
        raise ValueError(f"No readable text could be extracted from {file_path}")

    return valid_pages
