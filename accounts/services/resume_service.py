from pathlib import Path

MAX_RESUME_CONTEXT_CHARS = 12_000


def extract_resume_text(resume_file):
    """Extract a bounded text context from a PDF or DOCX candidate resume."""
    suffix = Path(resume_file.name).suffix.lower()
    resume_file.open("rb")
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader

            text = "\n".join(page.extract_text() or "" for page in PdfReader(resume_file).pages)
        elif suffix == ".docx":
            from docx import Document

            document = Document(resume_file)
            paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            table_text = [
                cell.text
                for table in document.tables
                for row in table.rows
                for cell in row.cells
                if cell.text.strip()
            ]
            text = "\n".join(paragraphs + table_text)
        else:
            raise ValueError("Only PDF and DOCX resumes are supported.")
    finally:
        resume_file.close()

    normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not normalized:
        raise ValueError("No readable text was found in this resume.")
    return normalized[:MAX_RESUME_CONTEXT_CHARS]
