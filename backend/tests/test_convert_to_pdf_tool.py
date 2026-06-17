"""Tests for the community convert_to_pdf tool.

Exercises the ``@tool`` wrapper end-to-end through the sandbox path-resolution
layer using a fake runtime whose thread_data points at temp directories, so the
tests cover routing, the WeasyPrint/LibreOffice paths, and virtual-path handling.

The real Markdown render needs WeasyPrint's native libraries (pango/cairo); those
tests skip gracefully when the libraries are unavailable. The office path is
exercised by mocking ``subprocess`` so it runs without LibreOffice installed.
"""

import json
import os
import tempfile

import pytest

from deerflow.community.convert_to_pdf import tools as conv


class _FakeRuntime:
    def __init__(self, state: dict) -> None:
        self.state = state


@pytest.fixture
def sandbox(tmp_path):
    """A fake local-sandbox runtime plus helpers to address files by virtual path."""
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


def _weasyprint_ok() -> bool:
    try:
        from weasyprint import HTML

        probe = os.path.join(tempfile.gettempdir(), "_wp_probe.pdf")
        HTML(string="<p>x</p>").write_pdf(probe)
        return True
    except Exception:
        return False


requires_weasyprint = pytest.mark.skipif(not _weasyprint_ok(), reason="WeasyPrint native libraries unavailable")


def _call(runtime, **kwargs) -> dict:
    return json.loads(conv.convert_to_pdf_tool.func(runtime=runtime, **kwargs))


# --------------------------------------------------------------------------- #
# Markdown → PDF (WeasyPrint)
# --------------------------------------------------------------------------- #
@requires_weasyprint
def test_markdown_with_chinese_and_table(sandbox):
    runtime, virtual, host = sandbox
    host("report.md").write_text(
        "# 财务知识库\n\n这是中文段落。\n\n| 项目 | 金额 |\n| --- | --- |\n| 差旅 | 100 |\n",
        encoding="utf-8",
    )

    result = _call(runtime, input_path=virtual("report.md"))
    assert result["status"] == "ok"
    assert result["engine"] == "weasyprint"
    assert result["output_path"] == virtual("report.pdf")
    assert result["size"] > 0
    assert host("report.pdf").is_file()
    assert host("report.pdf").read_bytes().startswith(b"%PDF")


@requires_weasyprint
def test_markdown_default_output_path(sandbox):
    runtime, virtual, host = sandbox
    host("doc.md").write_text("# Title\n", encoding="utf-8")

    result = _call(runtime, input_path=virtual("doc.md"))
    assert result["output_path"] == virtual("doc.pdf")
    assert host("doc.pdf").is_file()


@requires_weasyprint
def test_markdown_explicit_output_path(sandbox):
    runtime, virtual, host = sandbox
    host("src.md").write_text("# Hi\n", encoding="utf-8")

    result = _call(runtime, input_path=virtual("src.md"), output_path=virtual("custom.pdf"))
    assert result["output_path"] == virtual("custom.pdf")
    assert host("custom.pdf").is_file()


@requires_weasyprint
def test_markdown_title_and_custom_css(sandbox):
    runtime, virtual, host = sandbox
    host("styled.md").write_text("# Body\n", encoding="utf-8")

    result = _call(
        runtime,
        input_path=virtual("styled.md"),
        title="我的标题",
        custom_css="body { color: red; }",
    )
    assert result["status"] == "ok"
    assert host("styled.pdf").is_file()


# --------------------------------------------------------------------------- #
# Routing + error handling (no native deps required)
# --------------------------------------------------------------------------- #
def test_unsupported_extension_returns_error(sandbox):
    runtime, virtual, host = sandbox
    host("data.json").write_text("{}", encoding="utf-8")

    result = _call(runtime, input_path=virtual("data.json"))
    assert "error" in result
    assert ".json" in result["error"]
    assert ".docx" in result["error"]  # lists supported extensions


def test_input_file_not_found(sandbox):
    runtime, virtual, _ = sandbox
    result = _call(runtime, input_path=virtual("missing.md"))
    assert "error" in result
    assert "not found" in result["error"].lower()


def test_out_of_bounds_path_rejected(sandbox):
    runtime, _, _ = sandbox
    result = _call(runtime, input_path="/etc/passwd.md")
    assert "error" in result


# --------------------------------------------------------------------------- #
# Office → PDF (LibreOffice), mocked subprocess
# --------------------------------------------------------------------------- #
def test_office_missing_libreoffice_returns_error(sandbox, monkeypatch):
    runtime, virtual, host = sandbox
    host("sheet.xlsx").write_bytes(b"fake-xlsx")
    monkeypatch.setattr(conv.shutil, "which", lambda _name: None)

    result = _call(runtime, input_path=virtual("sheet.xlsx"))
    assert "error" in result
    assert "libreoffice" in result["error"].lower()


def test_office_conversion_success_mocked(sandbox, monkeypatch):
    runtime, virtual, host = sandbox
    host("memo.docx").write_bytes(b"fake-docx")

    monkeypatch.setattr(conv.shutil, "which", lambda _name: "/usr/bin/soffice")

    def fake_run(cmd, **kwargs):
        # Emulate LibreOffice writing "<stem>.pdf" into the --outdir argument.
        out_dir = cmd[cmd.index("--outdir") + 1]
        stem = os.path.splitext(os.path.basename(cmd[-1]))[0]
        with open(os.path.join(out_dir, stem + ".pdf"), "wb") as f:
            f.write(b"%PDF-1.4 fake")

        class _Proc:
            returncode = 0
            stdout = ""
            stderr = ""

        return _Proc()

    monkeypatch.setattr(conv.subprocess, "run", fake_run)

    result = _call(runtime, input_path=virtual("memo.docx"))
    assert result["status"] == "ok"
    assert result["engine"] == "libreoffice"
    assert result["output_path"] == virtual("memo.pdf")
    assert host("memo.pdf").read_bytes().startswith(b"%PDF")


def test_office_conversion_failure_masks_host_path(sandbox, monkeypatch):
    runtime, virtual, host = sandbox
    host("bad.docx").write_bytes(b"fake-docx")
    host_in = str(host("bad.docx"))

    monkeypatch.setattr(conv.shutil, "which", lambda _name: "/usr/bin/soffice")

    def fake_run(cmd, **kwargs):
        class _Proc:
            returncode = 1
            stdout = ""
            stderr = f"conversion error on {host_in}"

        return _Proc()

    monkeypatch.setattr(conv.subprocess, "run", fake_run)

    result = _call(runtime, input_path=virtual("bad.docx"))
    assert "error" in result
    # Host temp path must be masked out of the surfaced error.
    assert str(host("").parent) not in result["error"]
