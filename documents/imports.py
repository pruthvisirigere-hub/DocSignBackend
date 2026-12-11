"""Turns an uploaded .txt/.md/.docx file into the sanitized HTML the
rich-text editor reads/writes (`documentsDocumentModel.content`)."""

from html import escape

import bleach
import markdown
from docx import Document as DocxDocument

ALLOWED_EXTENSIONS = {"txt": "TXT", "md": "MD", "docx": "DOCX"}

ALLOWED_TAGS = ["p", "br", "strong", "em", "u", "h1", "h2", "h3", "ul", "ol", "li", "blockquote"]

_HEADING_TAGS = {"Heading 1": "h1", "Heading 2": "h2", "Heading 3": "h3"}


class UnsupportedFileType(ValueError):
    pass


def file_type_for(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileType("Unsupported file type. Allowed: .txt, .md, .docx")
    return ALLOWED_EXTENSIONS[ext]


def sanitize_html(html):
    return bleach.clean(html, tags=ALLOWED_TAGS, attributes={}, strip=True)


def _txt_to_html(raw_bytes):
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = [f"<p>{escape(line)}</p>" if line else "<p><br></p>" for line in text.splitlines()]
    return "\n".join(lines) or "<p><br></p>"


def _md_to_html(raw_bytes):
    text = raw_bytes.decode("utf-8", errors="replace")
    return markdown.markdown(text)


def _run_to_html(run):
    text = escape(run.text)
    if not text:
        return ""
    if run.bold:
        text = f"<strong>{text}</strong>"
    if run.italic:
        text = f"<em>{text}</em>"
    if run.underline:
        text = f"<u>{text}</u>"
    return text


def _docx_to_html(django_file):
    doc = DocxDocument(django_file)
    html_parts = []
    list_items, list_tag = [], None

    def flush_list():
        nonlocal list_items, list_tag
        if list_items:
            html_parts.append(f"<{list_tag}>" + "".join(list_items) + f"</{list_tag}>")
        list_items, list_tag = [], None

    for paragraph in doc.paragraphs:
        style = paragraph.style.name if paragraph.style else ""
        inline = "".join(_run_to_html(run) for run in paragraph.runs) or escape(paragraph.text)

        if style in _HEADING_TAGS:
            flush_list()
            html_parts.append(f"<{_HEADING_TAGS[style]}>{inline}</{_HEADING_TAGS[style]}>")
        elif style in ("List Bullet", "List Number"):
            tag = "ul" if style == "List Bullet" else "ol"
            if list_tag and list_tag != tag:
                flush_list()
            list_tag = tag
            list_items.append(f"<li>{inline}</li>")
        else:
            flush_list()
            if inline.strip():
                html_parts.append(f"<p>{inline}</p>")

    flush_list()
    return "\n".join(html_parts) or "<p><br></p>"


def extract_html_content(file_type, django_file):
    """`django_file` is any Django UploadedFile; returns sanitized HTML."""
    if file_type == "TXT":
        html = _txt_to_html(django_file.read())
    elif file_type == "MD":
        html = _md_to_html(django_file.read())
    elif file_type == "DOCX":
        html = _docx_to_html(django_file)
    else:
        raise UnsupportedFileType("Unsupported file type. Allowed: .txt, .md, .docx")
    django_file.seek(0)
    return sanitize_html(html)
