from __future__ import annotations
from paths import WORKSPACE_DIR

import csv
import re
from pathlib import Path
from typing import Any

from docx import Document
from openpyxl import Workbook, load_workbook
from pptx import Presentation
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

WORKSPACE = WORKSPACE_DIR

SUPPORTED_FORMATS = {
    ".pdf", ".docx", ".txt", ".md",
    ".csv", ".pptx", ".xlsx",
}


def safe_filename(filename: str) -> Path:
    if not isinstance(filename, str) or len(filename) > 150:
        raise ValueError("Invalid filename.")

    name = Path(filename).name

    if (
        not name
        or name in {".", ".."}
        or name != filename
        or not re.fullmatch(r"[\w .-]+", name)
    ):
        raise ValueError("Use a simple filename without folder paths.")

    target = (WORKSPACE / name).resolve()

    if WORKSPACE.resolve() not in target.parents:
        raise ValueError("File must remain inside the JARVIS workspace.")

    if target.suffix.lower() not in SUPPORTED_FORMATS:
        raise ValueError("Unsupported document format.")

    return target


def extract_document_text(path: Path) -> str:
    ext = path.suffix.lower()

    if ext not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported format: {ext}")

    if ext == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    if ext == ".docx":
        doc = Document(str(path))
        return "\n".join(
            paragraph.text for paragraph in doc.paragraphs
        )

    if ext in {".txt", ".md"}:
        return path.read_text(
            encoding="utf-8",
            errors="replace",
        )

    if ext == ".csv":
        with path.open(
            encoding="utf-8-sig",
            newline="",
        ) as file:
            return "\n".join(
                ", ".join(row)
                for row in csv.reader(file)
            )

    if ext == ".pptx":
        presentation = Presentation(str(path))
        slides = []

        for number, slide in enumerate(presentation.slides, start=1):
            content = [
                shape.text
                for shape in slide.shapes
                if shape.has_text_frame
            ]
            slides.append(f"Slide {number}\n" + "\n".join(content))

        return "\n\n".join(slides)

    if ext == ".xlsx":
        workbook = load_workbook(
            path,
            read_only=True,
            data_only=True,
        )

        output = []

        for sheet in workbook.worksheets:
            output.append(f"Sheet: {sheet.title}")

            for row in sheet.iter_rows(values_only=True):
                output.append(
                    " | ".join(
                        str(value) if value is not None else ""
                        for value in row
                    )
                )

        workbook.close()
        return "\n".join(output)

    raise ValueError("Unsupported document format.")


def _xml_escape(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def create_pdf(path: Path, title: str, content: str) -> None:
    styles = getSampleStyleSheet()
    story = [
        Paragraph(_xml_escape(title), styles["Title"]),
        Spacer(1, 0.25 * inch),
    ]

    for line in content.splitlines():
        clean_line = _xml_escape(line)

        if line.strip():
            story.append(Paragraph(clean_line, styles["BodyText"]))
            story.append(Spacer(1, 6))
        else:
            story.append(Spacer(1, 10))

    SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=50,
        bottomMargin=50,
    ).build(story)


def create_docx(path: Path, title: str, content: str) -> None:
    doc = Document()
    doc.add_heading(title, 0)

    for line in content.splitlines():
        if line.strip():
            doc.add_paragraph(line)

    doc.save(path)


def create_txt(path: Path, title: str, content: str) -> None:
    path.write_text(f"{title}\n\n{content}", encoding="utf-8")


def create_md(path: Path, title: str, content: str) -> None:
    path.write_text(f"# {title}\n\n{content}", encoding="utf-8")


def create_csv(path: Path, task: dict[str, Any]) -> None:
    headers = task.get("headers")
    rows = task.get("rows", [])

    if headers is not None and (
        not isinstance(headers, (list, tuple))
        or len(headers) > 100
        or any(
            not isinstance(cell, (str, int, float, bool, type(None)))
            for cell in headers
        )
    ):
        raise ValueError("CSV headers must be a list of simple values.")

    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError("CSV rows must be a list of at most 10,000 rows.")

    if any(
        not isinstance(row, (list, tuple))
        or len(row) > 100
        or any(
            not isinstance(cell, (str, int, float, bool, type(None)))
            for cell in row
        )
        for row in rows
    ):
        raise ValueError("CSV must contain rows of simple values.")

    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        if headers:
            writer.writerow(headers)
        writer.writerows(rows)


def create_xlsx(path: Path, task: dict[str, Any]) -> None:
    headers = task.get("headers")
    rows = task.get("rows", [])

    if headers is not None and (
        not isinstance(headers, (list, tuple))
        or len(headers) > 100
        or any(
            not isinstance(cell, (str, int, float, bool, type(None)))
            for cell in headers
        )
    ):
        raise ValueError("Excel headers must be a list of simple values.")

    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError("Excel rows must be a list of at most 10,000 rows.")

    if any(
        not isinstance(row, (list, tuple))
        or len(row) > 100
        or any(
            not isinstance(cell, (str, int, float, bool, type(None)))
            for cell in row
        )
        for row in rows
    ):
        raise ValueError("Excel must contain rows of simple values.")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "JARVIS Data"

    if headers:
        sheet.append(list(headers))
    for row in rows:
        sheet.append(list(row))

    workbook.save(path)


def create_pptx(path: Path, title: str, content: str) -> None:
    presentation = Presentation()

    slides = [
        part.strip()
        for part in content.split("\n---\n")
        if part.strip()
    ]

    if not slides:
        slides = [content]

    if len(slides) > 50:
        raise ValueError("Maximum 50 presentation slides allowed.")

    for index, slide_content in enumerate(slides):
        slide = presentation.slides.add_slide(presentation.slide_layouts[1])
        slide_title = title if index == 0 else f"{title} - Slide {index + 1}"
        slide.shapes.title.text = slide_title
        slide.placeholders[1].text = slide_content

    presentation.save(path)


async def run_document_agent(task: dict[str, Any]) -> dict[str, Any]:
    action = str(task.get("action") or "create").lower()
    filename = task.get("filename", "")

    if not isinstance(filename, str) or not filename:
        return {
            "agent": "Document Agent",
            "status": "rejected",
            "result": "A filename is required.",
        }

    if action in {"validate", "validate_document"}:
        if Path(filename).name != filename:
            return {
                "agent": "Document Agent",
                "status": "rejected",
                "result": "Only workspace filenames are allowed.",
            }

        path = (WORKSPACE / filename).resolve()

        if WORKSPACE.resolve() not in path.parents:
            return {
                "agent": "Document Agent",
                "status": "rejected",
                "result": "Invalid document path.",
            }

        if not path.is_file():
            return {
                "agent": "Document Agent",
                "status": "failed",
                "result": f"File not found: {filename}",
            }

        if path.suffix.lower() != ".pdf":
            return {
                "agent": "Document Agent",
                "status": "rejected",
                "result": "Validation currently supports PDF files only.",
            }

        try:
            reader = PdfReader(str(path), strict=False)

            if reader.is_encrypted:
                raise ValueError("PDF is encrypted and cannot be validated.")

            page_count = len(reader.pages)
            if page_count == 0:
                raise ValueError("PDF contains no pages.")

            text_length = sum(
                len(page.extract_text() or "")
                for page in reader.pages
            )

            return {
                "agent": "Document Agent",
                "status": "completed",
                "result": {
                    "filename": filename,
                    "valid": True,
                    "format": "PDF",
                    "pages": page_count,
                    "size_bytes": path.stat().st_size,
                    "extractable_characters": text_length,
                    "message": "PDF structure is readable.",
                },
            }

        except Exception as exc:
            return {
                "agent": "Document Agent",
                "status": "failed",
                "result": f"PDF validation failed: {str(exc)[:300]}",
            }

    if action in {"read", "read_document", "extract", "extract_text"}:
        if Path(filename).name != filename:
            return {
                "agent": "Document Agent",
                "status": "rejected",
                "result": "Only workspace filenames are allowed.",
            }

        path = (WORKSPACE / filename).resolve()
        if WORKSPACE.resolve() not in path.parents:
            return {
                "agent": "Document Agent",
                "status": "rejected",
                "result": "Invalid document path.",
            }

        if not path.is_file():
            return {
                "agent": "Document Agent",
                "status": "failed",
                "result": f"File not found: {filename}",
            }

        try:
            content = extract_document_text(path)
            return {
                "agent": "Document Agent",
                "status": "completed",
                "result": {
                    "filename": filename,
                    "characters": len(content),
                    "content": content[:20000],
                },
            }
        except Exception as exc:
            return {
                "agent": "Document Agent",
                "status": "failed",
                "result": str(exc),
            }

    if action not in {"create", "create_document", "generate"}:
        return {
            "agent": "Document Agent",
            "status": "rejected",
            "result": f"Unsupported document action: {action}",
        }

    title = task.get("title", "JARVIS Document")
    content = task.get("content", "")

    try:
        if not isinstance(title, str) or len(title) > 300:
            raise ValueError("Invalid document title.")

        if not isinstance(content, str) or len(content) > 200000:
            raise ValueError("Invalid document content.")

        target = safe_filename(filename)

        if target.exists():
            return {
                "agent": "Document Agent",
                "status": "needs_approval",
                "result": f"{filename} already exists. No changes made.",
            }

        extension = target.suffix.lower()

        if extension == ".pdf":
            create_pdf(target, title, content)
        elif extension == ".docx":
            create_docx(target, title, content)
        elif extension == ".txt":
            create_txt(target, title, content)
        elif extension == ".md":
            create_md(target, title, content)
        elif extension == ".csv":
            create_csv(target, task)
        elif extension == ".xlsx":
            create_xlsx(target, task)
        elif extension == ".pptx":
            create_pptx(target, title, content)

        return {
            "agent": "Document Agent",
            "status": "completed",
            "result": {
                "filename": filename,
                "format": extension,
                "path": str(target),
                "size_bytes": target.stat().st_size,
            },
        }
    except ValueError as exc:
        return {
            "agent": "Document Agent",
            "status": "rejected",
            "result": str(exc),
        }
    except Exception as exc:
        return {
            "agent": "Document Agent",
            "status": "failed",
            "result": f"Document generation error: {str(exc)[:300]}",
        }
