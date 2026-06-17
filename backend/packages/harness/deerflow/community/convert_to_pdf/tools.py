"""Convert documents to PDF (no API key required).

A single tool, ``convert_to_pdf``, that the lead agent points at a document in
the sandbox ``/mnt/user-data`` tree and gets back a PDF. It routes by file
extension:

* ``.md`` / ``.markdown`` → ``markdown`` + **WeasyPrint**, applying a built-in
  CSS theme (A4, page numbers, styled tables / blockquotes / code) with CJK
  fonts so Chinese renders correctly. An optional title and custom CSS override
  the defaults.
* ``.docx`` / ``.xlsx`` / ``.pptx`` and other office formats → **LibreOffice
  headless** (``soffice --headless --convert-to pdf``) for high-fidelity output.

Structure mirrors the other community tools: pure host-path helper functions
(``_md_to_pdf`` / ``_office_to_pdf``) hold the logic and are unit-testable with
plain temp files, while the ``@tool`` wrapper only resolves the runtime's
sandbox virtual paths and delegates. Every expected failure is returned as a
JSON error string (with host paths masked) rather than raised, so a bad
argument never aborts the run.
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile

from langchain.tools import tool

from deerflow.tools.types import Runtime

logger = logging.getLogger(__name__)

# Markdown inputs handled by WeasyPrint.
_MD_EXTS = {".md", ".markdown"}

# Office / document inputs handled by LibreOffice headless. LibreOffice supports
# more than this, but we gate on a known set so unsupported inputs fail clearly.
_OFFICE_EXTS = {
    ".docx",
    ".doc",
    ".xlsx",
    ".xls",
    ".pptx",
    ".ppt",
    ".odt",
    ".ods",
    ".odp",
    ".rtf",
    ".csv",
    ".html",
    ".htm",
    ".txt",
}

# Max seconds to wait for a LibreOffice conversion before giving up.
_SOFFICE_TIMEOUT = 120

# Markdown extensions enabled for rich rendering (tables, code fences, anchors).
_MD_EXTENSIONS = ["tables", "fenced_code", "toc", "attr_list"]

# Built-in CSS theme for Markdown → PDF. CJK font stack first so Chinese text
# renders rather than showing tofu boxes.
_DEFAULT_CSS = """
@page {
    size: A4;
    margin: 2cm;
    @bottom-center {
        content: counter(page) " / " counter(pages);
        font-size: 9pt;
        color: #999;
    }
}
body {
    font-family: "Noto Sans CJK SC", "Noto Sans CJK", "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif;
    font-size: 11pt;
    line-height: 1.7;
    color: #333;
}
h1 {
    font-size: 20pt;
    color: #1a365d;
    border-bottom: 3px solid #2b6cb0;
    padding-bottom: 8px;
    margin-top: 0;
}
h2 {
    font-size: 16pt;
    color: #2b6cb0;
    border-bottom: 1px solid #bee3f8;
    padding-bottom: 6px;
    margin-top: 28px;
    page-break-after: avoid;
}
h3 {
    font-size: 13pt;
    color: #2c5282;
    margin-top: 20px;
    page-break-after: avoid;
}
h4 {
    font-size: 11.5pt;
    color: #2d3748;
    margin-top: 16px;
}
blockquote {
    border-left: 4px solid #2b6cb0;
    background: #ebf8ff;
    margin: 12px 0;
    padding: 10px 16px;
    font-size: 10pt;
    color: #4a5568;
}
table {
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
    font-size: 10pt;
}
th {
    background: #2b6cb0;
    color: white;
    padding: 8px 12px;
    text-align: left;
    font-weight: 600;
}
td {
    border: 1px solid #e2e8f0;
    padding: 6px 12px;
}
tr:nth-child(even) {
    background: #f7fafc;
}
strong {
    color: #1a365d;
}
hr {
    border: none;
    border-top: 2px solid #e2e8f0;
    margin: 24px 0;
}
code {
    background: #edf2f7;
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 10pt;
}
ul, ol {
    padding-left: 24px;
}
li {
    margin-bottom: 4px;
}
.page-break {
    page-break-before: always;
}
"""


class ConvertError(Exception):
    """An expected, user-facing failure surfaced as an error string (never raised to the agent)."""


# ---------------------------------------------------------------------------
# Path resolution + error formatting (wrapper-only; needs the tool runtime)
# ---------------------------------------------------------------------------
def _resolve_path(runtime: Runtime, virtual_path: str, *, read_only: bool) -> tuple[str, object]:
    """Validate and resolve a /mnt/user-data virtual path to a host path."""
    from deerflow.sandbox.tools import (
        get_thread_data,
        resolve_and_validate_user_data_path,
        validate_local_tool_path,
    )

    thread_data = get_thread_data(runtime)
    validate_local_tool_path(virtual_path, thread_data, read_only=read_only)
    host_path = resolve_and_validate_user_data_path(virtual_path, thread_data)
    return host_path, thread_data


def _error(message: str, thread_data: object | None = None) -> str:
    """Return a JSON error string with any local host paths masked."""
    from deerflow.sandbox.tools import mask_local_paths_in_output

    return json.dumps({"error": mask_local_paths_in_output(message, thread_data)}, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Conversion helpers (pure host paths; unit-testable without a runtime)
# ---------------------------------------------------------------------------
def _require_file(host_path: str) -> None:
    if not os.path.isfile(host_path):
        raise ConvertError(f"Input file not found: {host_path}")


def _md_to_pdf(input_host: str, output_host: str, title: str = "", custom_css: str = "") -> dict:
    """Render a Markdown file to PDF with WeasyPrint and the built-in theme."""
    import markdown
    from weasyprint import HTML

    _require_file(input_host)
    with open(input_host, encoding="utf-8") as f:
        md_content = f.read()

    html_body = markdown.markdown(md_content, extensions=_MD_EXTENSIONS)
    css = custom_css or _DEFAULT_CSS
    doc_title = title or os.path.splitext(os.path.basename(input_host))[0]
    full_html = f'<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<title>{doc_title}</title>\n<style>{css}</style>\n</head>\n<body>\n{html_body}\n</body>\n</html>'

    os.makedirs(os.path.dirname(output_host) or ".", exist_ok=True)
    try:
        HTML(string=full_html).write_pdf(output_host)
    except Exception as e:  # noqa: BLE001 - normalize any render/native-lib failure
        raise ConvertError(f"Markdown render failed: {e}") from e
    return {"engine": "weasyprint", "size": os.path.getsize(output_host)}


def _office_to_pdf(input_host: str, output_host: str) -> dict:
    """Convert an office document to PDF via LibreOffice headless."""
    _require_file(input_host)
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise ConvertError("LibreOffice (soffice) is not installed; office document conversion is unavailable in this environment.")

    os.makedirs(os.path.dirname(output_host) or ".", exist_ok=True)
    # Each call gets its own profile dir so concurrent conversions don't trip
    # LibreOffice's single-instance lock, plus a temp outdir we control.
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as profile_dir, tempfile.TemporaryDirectory(prefix="lo_out_") as out_dir:
        cmd = [
            soffice,
            f"-env:UserInstallation=file://{profile_dir}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            out_dir,
            input_host,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=_SOFFICE_TIMEOUT)
        except subprocess.TimeoutExpired as e:
            raise ConvertError(f"LibreOffice conversion timed out after {_SOFFICE_TIMEOUT}s") from e
        if proc.returncode != 0:
            raise ConvertError(f"LibreOffice conversion failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")

        produced = os.path.splitext(os.path.basename(input_host))[0] + ".pdf"
        produced_path = os.path.join(out_dir, produced)
        if not os.path.isfile(produced_path):
            raise ConvertError(f"LibreOffice did not produce a PDF for {os.path.basename(input_host)}")
        shutil.move(produced_path, output_host)
    return {"engine": "libreoffice", "size": os.path.getsize(output_host)}


def _default_output(input_virtual: str) -> str:
    """Default output virtual path: same directory and name, .pdf extension."""
    return os.path.splitext(input_virtual)[0] + ".pdf"


# ---------------------------------------------------------------------------
# Tool wrapper
# ---------------------------------------------------------------------------
@tool("convert_to_pdf", parse_docstring=True)
def convert_to_pdf_tool(runtime: Runtime, input_path: str, output_path: str = "", title: str = "", custom_css: str = "") -> str:
    """Convert a document to PDF. Markdown (.md) is rendered with a styled theme; Word/Excel/PowerPoint and other office formats are converted via LibreOffice.

    Args:
        input_path: /mnt/user-data virtual path to the source document (.md, .docx, .xlsx, .pptx, etc.).
        output_path: Optional /mnt/user-data virtual path for the PDF. Defaults to the input path with a .pdf extension.
        title: Optional document title for Markdown rendering (ignored for office formats).
        custom_css: Optional CSS to override the built-in Markdown theme (ignored for office formats).
    """
    ext = os.path.splitext(input_path)[1].lower()
    if ext not in _MD_EXTS and ext not in _OFFICE_EXTS:
        supported = ", ".join(sorted(_MD_EXTS | _OFFICE_EXTS))
        return _error(f"Unsupported file type {ext!r}. Supported extensions: {supported}")

    out_virtual = output_path or _default_output(input_path)
    try:
        host_in, _ = _resolve_path(runtime, input_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, out_virtual, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")

    try:
        if ext in _MD_EXTS:
            result = _md_to_pdf(host_in, host_out, title=title, custom_css=custom_css)
        else:
            result = _office_to_pdf(host_in, host_out)
    except ConvertError as e:
        return _error(str(e), thread_data)

    return json.dumps({"status": "ok", "output_path": out_virtual, **result}, ensure_ascii=False)
