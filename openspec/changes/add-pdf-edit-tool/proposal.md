## Why

Users frequently want to manipulate PDFs in natural language ("merge these two
files", "delete page 3 and rotate the rest", "black out every phone number",
"fill in this form"), but DeerFlow has no PDF editing capability — it can only
convert uploads to Markdown for reading. There is no way for the agent to
produce a modified PDF back to the user.

## What Changes

- Add a new community tool provider `pdf` exposing a set of composable
  PDF-manipulation tools that the lead agent (and inheriting subagents) drives by
  interpreting the user's prompt:
  - `pdf_info` — report metadata, page count, and a short per-page text preview
    so the agent can plan its edits.
  - `pdf_extract_text` — extract text (optionally for a page range) so the agent
    can locate content to act on.
  - `pdf_merge` — concatenate multiple PDFs into one.
  - `pdf_select_pages` — keep/delete/reorder pages by a page-spec (covers split,
    delete, extract, reorder).
  - `pdf_rotate` — rotate specified pages by 90/180/270 degrees.
  - `pdf_watermark` — stamp a text watermark across pages.
  - `pdf_redact` — find and permanently black out text matches.
  - `pdf_fill_form` — fill AcroForm fields from a field→value mapping.
- Add a new `pdf` tool group to `tool_groups:` and register every tool under it
  in `config.yaml` (config-only, following the existing community-tool pattern).
- Add dependencies `pypdf` (structural page ops, form fill, metadata) and
  `pymupdf` (text extraction, watermark, redaction) to the harness package.

All tools read an input PDF from and write the result to sandbox paths
(`/mnt/user-data/...`), returning a JSON status so the agent can chain calls and
then surface the output via `present_files`. There are no API or schema changes
and no breaking changes.

## Capabilities

### New Capabilities
- `pdf-edit-tools`: A set of agent tools for inspecting and modifying PDF files
  — text extraction, page operations (merge/select/reorder/rotate), watermarking,
  redaction, and form filling — composed by the agent from a user's prompt and
  written back as a new PDF.

### Modified Capabilities
<!-- None — no existing spec's requirements change. -->

## Impact

- **New code**: `backend/packages/harness/deerflow/community/pdf/` (`__init__.py`,
  `tools.py`).
- **Config**: `config.yaml` — new `pdf` entry under `tool_groups:` and one entry
  per tool under `tools:` (`use: deerflow.community.pdf.tools:<fn>`).
- **Dependencies**: add `pypdf` and `pymupdf` to
  `backend/packages/harness/pyproject.toml`.
- **Runtime**: requires a backend restart to load the new tools; no API or schema
  changes.
