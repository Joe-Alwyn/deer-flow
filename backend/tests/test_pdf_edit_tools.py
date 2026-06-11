"""Tests for the community PDF edit tools.

Exercises the ``@tool`` wrappers end-to-end through the sandbox path-resolution
layer using a fake runtime whose thread_data points at temp directories, so the
tests cover both the pypdf/pymupdf logic and the virtual-path handling.
"""

import json

import fitz
import pytest

from deerflow.community.pdf import tools as pdf


class _FakeRuntime:
    def __init__(self, state: dict) -> None:
        self.state = state


@pytest.fixture
def sandbox(tmp_path):
    """A fake local-sandbox runtime plus helpers to build/address PDFs."""
    workspace = tmp_path / "workspace"
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    for d in (workspace, uploads, outputs):
        d.mkdir()

    runtime = _FakeRuntime(
        {
            "thread_data": {
                "workspace_path": str(workspace),
                "uploads_path": str(uploads),
                "outputs_path": str(outputs),
            },
            "sandbox": {"sandbox_id": "local:test"},
        }
    )

    def virtual(name: str) -> str:
        return f"/mnt/user-data/outputs/{name}"

    def host(name: str):
        return outputs / name

    return runtime, virtual, host


def _make_text_pdf(path, pages: int = 3) -> None:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {i + 1} hello phone 555-1234")
    doc.save(str(path))
    doc.close()


def _make_blank_pdf(path) -> None:
    doc = fitz.open()
    doc.new_page()
    doc.save(str(path))
    doc.close()


def _make_form_pdf(path) -> None:
    doc = fitz.open()
    page = doc.new_page()
    widget = fitz.Widget()
    widget.field_name = "full_name"
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.rect = fitz.Rect(72, 72, 300, 96)
    page.add_widget(widget)
    doc.save(str(path))
    doc.close()


def _text_of(path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(p.get_text() for p in doc)
    finally:
        doc.close()


# --------------------------------------------------------------------------- #
# 6.2 — inspect tools
# --------------------------------------------------------------------------- #
def test_pdf_info_reports_pages_and_metadata(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=3)

    result = json.loads(pdf.pdf_info_tool.func(runtime=runtime, file_path=virtual("src.pdf")))
    assert result["page_count"] == 3
    assert isinstance(result["metadata"], dict)
    assert len(result["pages"]) == 3
    assert "hello" in result["pages"][0]["preview"]


def test_pdf_extract_text_page_range(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=3)

    result = json.loads(pdf.pdf_extract_text_tool.func(runtime=runtime, file_path=virtual("src.pdf"), page_range="2-3"))
    assert "Page 2" in result["text"]
    assert "Page 3" in result["text"]
    assert "Page 1" not in result["text"]


def test_pdf_extract_text_image_only_returns_no_text(sandbox):
    runtime, virtual, host = sandbox
    _make_blank_pdf(host("blank.pdf"))

    result = json.loads(pdf.pdf_extract_text_tool.func(runtime=runtime, file_path=virtual("blank.pdf")))
    assert result["text"] == ""
    assert "no text" in result["message"].lower()


# --------------------------------------------------------------------------- #
# 6.3 — page operations
# --------------------------------------------------------------------------- #
def test_pdf_merge_page_count(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("a.pdf"), pages=2)
    _make_text_pdf(host("b.pdf"), pages=3)

    result = json.loads(
        pdf.pdf_merge_tool.func(
            runtime=runtime,
            input_paths=[virtual("a.pdf"), virtual("b.pdf")],
            output_path=virtual("merged.pdf"),
        )
    )
    assert result["status"] == "ok"
    assert result["pages"] == 5
    assert fitz.open(str(host("merged.pdf"))).page_count == 5


def test_pdf_select_pages_subset_and_reorder(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=5)

    subset = json.loads(
        pdf.pdf_select_pages_tool.func(runtime=runtime, file_path=virtual("src.pdf"), pages="1,3-4", output_path=virtual("sub.pdf"))
    )
    assert subset["pages"] == 3
    assert subset["selected"] == [1, 3, 4]

    pdf.pdf_select_pages_tool.func(runtime=runtime, file_path=virtual("src.pdf"), pages="5,1", output_path=virtual("re.pdf"))
    out_text = _text_of(host("re.pdf"))
    assert out_text.index("Page 5") < out_text.index("Page 1")


def test_pdf_select_pages_out_of_range_errors(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=3)

    result = json.loads(
        pdf.pdf_select_pages_tool.func(runtime=runtime, file_path=virtual("src.pdf"), pages="1,9", output_path=virtual("x.pdf"))
    )
    assert "error" in result
    assert "9" in result["error"]
    assert not host("x.pdf").exists()


def test_pdf_rotate_and_invalid_degrees(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=2)

    ok = json.loads(
        pdf.pdf_rotate_tool.func(runtime=runtime, file_path=virtual("src.pdf"), pages="2", degrees=90, output_path=virtual("rot.pdf"))
    )
    assert ok["rotated_pages"] == [2]
    assert fitz.open(str(host("rot.pdf")))[1].rotation == 90

    bad = json.loads(
        pdf.pdf_rotate_tool.func(runtime=runtime, file_path=virtual("src.pdf"), pages="1", degrees=45, output_path=virtual("bad.pdf"))
    )
    assert "error" in bad
    assert "90" in bad["error"]


# --------------------------------------------------------------------------- #
# 6.4 — content tools
# --------------------------------------------------------------------------- #
def test_pdf_watermark_on_every_page(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=3)

    result = json.loads(
        pdf.pdf_watermark_tool.func(runtime=runtime, file_path=virtual("src.pdf"), text="DRAFT", output_path=virtual("wm.pdf"))
    )
    assert result["status"] == "ok"
    doc = fitz.open(str(host("wm.pdf")))
    assert all("DRAFT" in page.get_text() for page in doc)


def test_pdf_redact_removes_text_and_counts(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=3)

    result = json.loads(
        pdf.pdf_redact_tool.func(runtime=runtime, file_path=virtual("src.pdf"), search="555-1234", output_path=virtual("rd.pdf"))
    )
    assert result["matches_removed"] == 3
    assert "555-1234" not in _text_of(host("rd.pdf"))


def test_pdf_redact_zero_matches(sandbox):
    runtime, virtual, host = sandbox
    _make_text_pdf(host("src.pdf"), pages=1)

    result = json.loads(
        pdf.pdf_redact_tool.func(runtime=runtime, file_path=virtual("src.pdf"), search="not-present-xyz", output_path=virtual("rd0.pdf"))
    )
    assert result["matches_removed"] == 0
    assert host("rd0.pdf").exists()


def test_pdf_fill_form_known_and_unknown_fields(sandbox):
    runtime, virtual, host = sandbox
    _make_form_pdf(host("form.pdf"))

    result = json.loads(
        pdf.pdf_fill_form_tool.func(
            runtime=runtime,
            file_path=virtual("form.pdf"),
            fields={"full_name": "Ada Lovelace", "nope": "x"},
            output_path=virtual("filled.pdf"),
        )
    )
    assert "full_name" in result["filled_fields"]
    assert result["unknown_fields"] == ["nope"]

    from pypdf import PdfReader

    filled = PdfReader(str(host("filled.pdf"))).get_fields()
    assert filled["full_name"].get("/V") == "Ada Lovelace"


# --------------------------------------------------------------------------- #
# 6.5 — missing input file returns an error for every tool
# --------------------------------------------------------------------------- #
def test_missing_input_returns_error_for_every_tool(sandbox):
    runtime, virtual, _ = sandbox
    missing = virtual("does-not-exist.pdf")
    out = virtual("out.pdf")

    calls = [
        pdf.pdf_info_tool.func(runtime=runtime, file_path=missing),
        pdf.pdf_extract_text_tool.func(runtime=runtime, file_path=missing),
        pdf.pdf_merge_tool.func(runtime=runtime, input_paths=[missing, missing], output_path=out),
        pdf.pdf_select_pages_tool.func(runtime=runtime, file_path=missing, pages="1", output_path=out),
        pdf.pdf_rotate_tool.func(runtime=runtime, file_path=missing, pages="1", degrees=90, output_path=out),
        pdf.pdf_watermark_tool.func(runtime=runtime, file_path=missing, text="X", output_path=out),
        pdf.pdf_redact_tool.func(runtime=runtime, file_path=missing, search="X", output_path=out),
        pdf.pdf_fill_form_tool.func(runtime=runtime, file_path=missing, fields={"a": "b"}, output_path=out),
    ]
    for raw in calls:
        result = json.loads(raw)
        assert "error" in result, raw
