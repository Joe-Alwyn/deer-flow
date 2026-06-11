"""PDF Edit Tools — inspect and modify PDFs (no API key required).

A set of composable PDF primitives the lead agent drives by interpreting the
user's prompt. Each tool reads its input from and writes its output to sandbox
``/mnt/user-data`` virtual paths and returns a JSON status (or a clear error
string) rather than raising, so a bad argument never aborts the run.

Structure mirrors the other community tools: pure host-path helper functions
(``_info``, ``_merge``, …) hold the logic and are unit-testable with plain temp
files, while the ``@tool`` wrappers only resolve the runtime's sandbox paths and
delegate. ``pypdf`` handles structural ops (merge / select / rotate / form
fill); ``pymupdf`` (``fitz``) handles content ops (text extraction / watermark /
redaction).
"""

import json
import logging
import os

from langchain.tools import tool

from deerflow.tools.types import Runtime

logger = logging.getLogger(__name__)

# Per-page preview length returned by pdf_info.
_PREVIEW_CHARS = 200


class PdfToolError(Exception):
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
# Shared host-path helpers
# ---------------------------------------------------------------------------
def _require_file(host_path: str) -> None:
    if not os.path.isfile(host_path):
        raise PdfToolError(f"Input file not found: {host_path}")


def _open_fitz(host_path: str):
    """Open a PDF with PyMuPDF, raising PdfToolError on missing/encrypted/corrupt files."""
    import fitz

    _require_file(host_path)
    try:
        doc = fitz.open(host_path)
    except Exception as e:  # noqa: BLE001 - normalize any open failure
        raise PdfToolError(f"Could not open PDF ({host_path}): {e}") from e
    if doc.is_encrypted and not doc.authenticate(""):
        doc.close()
        raise PdfToolError("PDF is encrypted and cannot be opened without a password")
    return doc


def _open_reader(host_path: str):
    """Open a PDF with pypdf, raising PdfToolError on missing/encrypted/corrupt files."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    _require_file(host_path)
    try:
        reader = PdfReader(host_path)
    except PdfReadError as e:
        raise PdfToolError(f"Could not open PDF ({host_path}): {e}") from e
    if reader.is_encrypted:
        try:
            decrypted = reader.decrypt("")
        except Exception as e:  # noqa: BLE001
            raise PdfToolError("PDF is encrypted and cannot be opened without a password") from e
        if not decrypted:
            raise PdfToolError("PDF is encrypted and cannot be opened without a password")
    return reader


def _write_pypdf(writer, host_output: str) -> None:
    parent = os.path.dirname(host_output)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(host_output, "wb") as f:
        writer.write(f)


def _parse_page_spec(spec: str, page_count: int) -> list[int]:
    """Parse a 1-based page spec like ``"1,3-5,8"`` into ordered 0-based indices.

    Order is preserved so the same parser drives reordering. Raises PdfToolError
    on malformed tokens or out-of-range page numbers.
    """
    if not spec or not spec.strip():
        raise PdfToolError("Empty page spec")

    pages: list[int] = []
    for raw in spec.split(","):
        token = raw.strip()
        if not token:
            continue
        if "-" in token:
            start_str, _, end_str = token.partition("-")
            try:
                start, end = int(start_str), int(end_str)
            except ValueError:
                raise PdfToolError(f"Invalid page range: {token!r}")
            if start > end:
                raise PdfToolError(f"Invalid page range (start > end): {token!r}")
            candidates = range(start, end + 1)
        else:
            try:
                candidates = [int(token)]
            except ValueError:
                raise PdfToolError(f"Invalid page number: {token!r}")
        for n in candidates:
            if n < 1 or n > page_count:
                raise PdfToolError(f"Page {n} out of range (document has {page_count} pages)")
            pages.append(n - 1)

    if not pages:
        raise PdfToolError("Page spec selected no pages")
    return pages


# ---------------------------------------------------------------------------
# Core operations (host paths in; plain data out)
# ---------------------------------------------------------------------------
def _info(host_path: str) -> dict:
    doc = _open_fitz(host_path)
    try:
        previews = []
        for i in range(doc.page_count):
            text = " ".join(doc[i].get_text().split())
            previews.append({"page": i + 1, "preview": text[:_PREVIEW_CHARS]})
        metadata = {k: v for k, v in (doc.metadata or {}).items() if v}
        return {"page_count": doc.page_count, "metadata": metadata, "pages": previews}
    finally:
        doc.close()


def _extract_text(host_path: str, page_range: str | None = None) -> dict:
    doc = _open_fitz(host_path)
    try:
        indices = _parse_page_spec(page_range, doc.page_count) if page_range else range(doc.page_count)
        parts = [doc[i].get_text() for i in indices]
        text = "\n".join(parts)
        if not text.strip():
            return {"text": "", "message": "No text found (the PDF may be scanned or image-only)"}
        return {"text": text}
    finally:
        doc.close()


def _merge(host_inputs: list[str], host_output: str) -> dict:
    from pypdf import PdfWriter

    if len(host_inputs) < 2:
        raise PdfToolError("pdf_merge needs at least two input files")
    writer = PdfWriter()
    for path in host_inputs:
        reader = _open_reader(path)
        for page in reader.pages:
            writer.add_page(page)
    _write_pypdf(writer, host_output)
    return {"pages": len(writer.pages)}


def _select_pages(host_input: str, spec: str, host_output: str) -> dict:
    from pypdf import PdfWriter

    reader = _open_reader(host_input)
    indices = _parse_page_spec(spec, len(reader.pages))
    writer = PdfWriter()
    for i in indices:
        writer.add_page(reader.pages[i])
    _write_pypdf(writer, host_output)
    return {"pages": len(indices), "selected": [i + 1 for i in indices]}


def _rotate(host_input: str, spec: str, degrees: int, host_output: str) -> dict:
    from pypdf import PdfWriter

    if degrees % 90 != 0:
        raise PdfToolError(f"degrees must be a multiple of 90 (got {degrees})")
    reader = _open_reader(host_input)
    targets = set(_parse_page_spec(spec, len(reader.pages)))
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i in targets:
            page.rotate(degrees)
        writer.add_page(page)
    _write_pypdf(writer, host_output)
    return {"rotated_pages": sorted(n + 1 for n in targets), "degrees": degrees % 360}


def _watermark(host_input: str, text: str, host_output: str) -> dict:
    if not text or not text.strip():
        raise PdfToolError("Watermark text is empty")
    doc = _open_fitz(host_input)
    try:
        for page in doc:
            point = (page.rect.width * 0.12, page.rect.height * 0.5)
            page.insert_text(point, text, fontsize=42, color=(0.6, 0.6, 0.6), overlay=True)
        doc.save(host_output)
        return {"pages": doc.page_count}
    finally:
        doc.close()


def _redact(host_input: str, search: str, host_output: str) -> dict:
    if not search or not search.strip():
        raise PdfToolError("Search term is empty")
    doc = _open_fitz(host_input)
    try:
        matches = 0
        for page in doc:
            rects = page.search_for(search)
            for rect in rects:
                page.add_redact_annot(rect, fill=(0, 0, 0))
            if rects:
                page.apply_redactions()
                matches += len(rects)
        doc.save(host_output)
        return {"matches_removed": matches}
    finally:
        doc.close()


def _fill_form(host_input: str, fields: dict, host_output: str) -> dict:
    from pypdf import PdfWriter

    if not isinstance(fields, dict) or not fields:
        raise PdfToolError("fields must be a non-empty mapping of field name to value")
    reader = _open_reader(host_input)
    existing = reader.get_fields() or {}
    known = {k: v for k, v in fields.items() if k in existing}
    unknown = [k for k in fields if k not in existing]

    writer = PdfWriter()
    writer.append(reader)
    if known:
        for page in writer.pages:
            writer.update_page_form_field_values(page, known)
    _write_pypdf(writer, host_output)

    result: dict = {"filled_fields": list(known.keys())}
    if unknown:
        result["unknown_fields"] = unknown
        result["message"] = f"These field names do not exist in the form: {', '.join(unknown)}"
    return result


# ---------------------------------------------------------------------------
# Tool wrappers
# ---------------------------------------------------------------------------
@tool("pdf_info", parse_docstring=True)
def pdf_info_tool(runtime: Runtime, file_path: str) -> str:
    """Inspect a PDF: report its page count, document metadata, and a short text preview of each page. Use this first to plan edits.

    Args:
        file_path: /mnt/user-data virtual path to the PDF file.
    """
    try:
        host, thread_data = _resolve_path(runtime, file_path, read_only=True)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path {file_path!r}: {e}")
    try:
        return json.dumps(_info(host), ensure_ascii=False, indent=2)
    except PdfToolError as e:
        return _error(str(e), thread_data)


@tool("pdf_extract_text", parse_docstring=True)
def pdf_extract_text_tool(runtime: Runtime, file_path: str, page_range: str = "") -> str:
    """Extract the text of a PDF (optionally limited to a page range). Use this to read content and decide which pages or strings to act on.

    Args:
        file_path: /mnt/user-data virtual path to the PDF file.
        page_range: Optional 1-based page spec such as "2-4" or "1,3,5". Empty means the whole document.
    """
    try:
        host, thread_data = _resolve_path(runtime, file_path, read_only=True)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path {file_path!r}: {e}")
    try:
        return json.dumps(_extract_text(host, page_range or None), ensure_ascii=False)
    except PdfToolError as e:
        return _error(str(e), thread_data)


@tool("pdf_merge", parse_docstring=True)
def pdf_merge_tool(runtime: Runtime, input_paths: list[str], output_path: str) -> str:
    """Merge two or more PDFs into a single PDF, in the order given.

    Args:
        input_paths: List of /mnt/user-data virtual paths to the PDFs to concatenate, in order.
        output_path: /mnt/user-data virtual path to write the merged PDF to.
    """
    try:
        hosts = [_resolve_path(runtime, p, read_only=True)[0] for p in input_paths]
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _merge(hosts, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)


@tool("pdf_select_pages", parse_docstring=True)
def pdf_select_pages_tool(runtime: Runtime, file_path: str, pages: str, output_path: str) -> str:
    """Produce a new PDF containing only the named pages, in the order given. Use this to split, extract, delete, or reorder pages.

    Args:
        file_path: /mnt/user-data virtual path to the source PDF.
        pages: 1-based page spec such as "1,3-5,8". Order is preserved, so "3,1,2" reorders pages.
        output_path: /mnt/user-data virtual path to write the result to.
    """
    try:
        host, _ = _resolve_path(runtime, file_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _select_pages(host, pages, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)


@tool("pdf_rotate", parse_docstring=True)
def pdf_rotate_tool(runtime: Runtime, file_path: str, pages: str, degrees: int, output_path: str) -> str:
    """Rotate the named pages of a PDF by a multiple of 90 degrees (clockwise).

    Args:
        file_path: /mnt/user-data virtual path to the source PDF.
        pages: 1-based page spec of pages to rotate, such as "2" or "1,3-4".
        degrees: Rotation in degrees; must be a multiple of 90 (e.g. 90, 180, 270).
        output_path: /mnt/user-data virtual path to write the result to.
    """
    try:
        host, _ = _resolve_path(runtime, file_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _rotate(host, pages, degrees, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)


@tool("pdf_watermark", parse_docstring=True)
def pdf_watermark_tool(runtime: Runtime, file_path: str, text: str, output_path: str) -> str:
    """Stamp a text watermark onto every page of a PDF.

    Args:
        file_path: /mnt/user-data virtual path to the source PDF.
        text: The watermark text to stamp on each page.
        output_path: /mnt/user-data virtual path to write the watermarked PDF to.
    """
    try:
        host, _ = _resolve_path(runtime, file_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _watermark(host, text, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)


@tool("pdf_redact", parse_docstring=True)
def pdf_redact_tool(runtime: Runtime, file_path: str, search: str, output_path: str) -> str:
    """Find every occurrence of the given text and permanently remove it (not merely cover it) from the output PDF.

    Args:
        file_path: /mnt/user-data virtual path to the source PDF.
        search: The exact text to find and redact.
        output_path: /mnt/user-data virtual path to write the redacted PDF to.
    """
    try:
        host, _ = _resolve_path(runtime, file_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _redact(host, search, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)


@tool("pdf_fill_form", parse_docstring=True)
def pdf_fill_form_tool(runtime: Runtime, file_path: str, fields: dict, output_path: str) -> str:
    """Fill an AcroForm PDF's fields from a mapping of field name to value.

    Args:
        file_path: /mnt/user-data virtual path to the form PDF.
        fields: Mapping of form field name to the value to write.
        output_path: /mnt/user-data virtual path to write the filled PDF to.
    """
    try:
        host, _ = _resolve_path(runtime, file_path, read_only=True)
        host_out, thread_data = _resolve_path(runtime, output_path, read_only=False)
    except Exception as e:  # noqa: BLE001
        return _error(f"Invalid path: {e}")
    try:
        result = _fill_form(host, fields, host_out)
    except PdfToolError as e:
        return _error(str(e), thread_data)
    return json.dumps({"status": "ok", "output_path": output_path, **result}, ensure_ascii=False)
