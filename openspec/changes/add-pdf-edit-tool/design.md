## Context

DeerFlow tools are LangChain `@tool` functions living under
`backend/packages/harness/deerflow/community/<provider>/tools.py`, wired
declaratively in `config.yaml` via a `use:` import path and grouped under
`tool_groups:`. Today the only PDF handling is upload-time conversion to
Markdown (`markitdown`); there is no way to emit a modified PDF.

"Modify a PDF by prompt" is open-ended, so rather than build one monolithic
"edit" tool that must itself interpret intent, we expose a **set of composable
PDF primitives** and let the lead agent (the LLM) translate the user's prompt
into a sequence of tool calls — the same pattern as web/file/bash tool groups.
Tools operate on sandbox paths and write a new output file, so the agent can
chain them (e.g. `pdf_info` → `pdf_select_pages` → `pdf_watermark`) and then
expose the result with `present_files`.

## Goals / Non-Goals

**Goals:**
- Give the agent a practical toolkit to inspect and modify PDFs: text
  extraction, page operations (merge/select/reorder/rotate), watermarking,
  redaction, and AcroForm filling.
- Keep each tool single-purpose, deterministic, and self-describing so the model
  can compose them reliably.
- Follow the existing community-tool pattern so registration is config-only.
- Never mutate the input file in place; always write a new output PDF.

**Non-Goals:**
- No in-place free-text re-flow / WYSIWYG content editing of arbitrary body text
  (PDFs are not a reflowable text format; that is the separate "content rewrite"
  approach the user did not pick).
- No OCR of scanned/image PDFs (text ops operate on the existing text layer).
- No conversion to/from Office formats (handled elsewhere by `markitdown`).
- No digital-signature creation/validation or encryption/password management in
  this change.

## Decisions

- **Composable primitives over one "edit" tool.** A primitive set lets the model
  plan multi-step edits and surfaces clear, testable behaviors. Alternative — a
  single `pdf_edit(prompt, file)` that internally calls an LLM — was rejected:
  it hides intent from the run, is hard to test, and duplicates the agent's own
  planning. The agent is already the interpreter of the prompt.
- **`pypdf` for structure, `pymupdf` for content.** `pypdf` (pure-Python) cleanly
  covers merge, page selection/reorder, rotation, metadata, and AcroForm filling
  with no native build. `pymupdf` (PyMuPDF/`fitz`) covers reliable text
  extraction, text-search-based redaction (true content removal, not just an
  overlay), and watermark stamping. Using both keeps each operation on the
  library that does it best. Alternative `pikepdf` (qpdf) was considered but
  `pypdf` is lighter and sufficient for structural ops; `pdfrw` is unmaintained.
- **Page specs as a compact string.** `pdf_select_pages` / `pdf_rotate` accept a
  1-based page spec like `"1,3-5,8"` (and `select_pages` honors order for
  reordering). This is concise for the model to emit and easy to validate.
- **Sandbox path in / out, JSON status return.** Inputs and `output_path` are
  sandbox virtual paths (`/mnt/user-data/...`); each tool returns a JSON string
  (`{"status","output_path","pages",...}` or `{"error": ...}`), consistent with
  existing community tools that return `str`. The agent then calls
  `present_files` on the output.
- **Defensive errors, never raise.** Invalid page specs, missing files,
  encrypted/corrupt PDFs, and missing form fields return a clear error string so
  a bad argument never aborts the run — mirroring existing community tools.
- **New `pdf` tool group.** Keeps grouping/access-control clean and lets
  operators enable/disable PDF editing as a unit, separate from `file:*` and
  `utility`.

## Risks / Trade-offs

- [Encrypted or corrupt PDFs] → Detect on open and return an actionable error
  ("file is encrypted / unreadable") instead of crashing.
- [Redaction that only draws a black box leaves text extractable] → Use
  PyMuPDF's redaction annotations + `apply_redactions()` so the underlying text
  is actually removed, not merely covered.
- [Scanned/image-only PDFs] → Text extraction/redaction find no text layer;
  return an empty/`no text found` result and document that OCR is out of scope.
- [Large PDFs / memory] → Operations load the document in memory; acceptable for
  typical user files. Page-range ops avoid rasterization. Document a soft size
  expectation rather than streaming in this round.
- [Two new dependencies] → Both are widely used and wheels exist for common
  platforms; `pymupdf` ships manylinux/macOS wheels, so no compiler is needed in
  the standard Docker image.
- [Path traversal] → Tools resolve only sandbox virtual paths; reuse the
  sandbox path-validation already applied to file tools.

## Migration Plan

1. Add `pypdf` and `pymupdf` to `backend/packages/harness/pyproject.toml` and
   sync the environment.
2. Add the `community/pdf/` module and the `config.yaml` group + tool entries.
3. Restart the backend to load the new tools.
4. Rollback is trivial: remove the `config.yaml` entries (and optionally the
   module + deps) and restart. No data or schema migration is involved.

## Open Questions

- Should watermark support image stamps (logo) in addition to text? Deferred —
  start with text watermark; image stamping can be a follow-up tool argument.
- Do we need a `pdf_add_annotation` (highlight/note) tool now, or is redaction +
  watermark enough for the first cut? Proposed as a follow-up if requested.
