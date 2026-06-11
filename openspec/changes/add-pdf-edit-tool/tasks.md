## 1. Dependencies and module scaffold

- [x] 1.1 Add `pypdf` and `pymupdf` to `backend/packages/harness/pyproject.toml`
      dependencies and sync the environment
- [x] 1.2 Create `backend/packages/harness/deerflow/community/pdf/__init__.py`
      exporting the tool functions
- [x] 1.3 Create `backend/packages/harness/deerflow/community/pdf/tools.py` with a
      shared helper to resolve/validate sandbox input paths and a defensive
      open-PDF helper (encrypted/corrupt → error string), plus a 1-based page-spec
      parser (e.g. `"1,3-5,8"`) that validates against page count

## 2. Inspect tools

- [x] 2.1 Implement `pdf_info` (`@tool`) returning page count, metadata, and a
      short per-page text preview as JSON
- [x] 2.2 Implement `pdf_extract_text` (`@tool`) accepting an optional page-range
      arg; return extracted text, and an empty/"no text found" result for
      image-only PDFs without raising

## 3. Page operation tools

- [x] 3.1 Implement `pdf_merge` (`@tool`) — concatenate input PDFs in order to an
      output path; return output path + page count
- [x] 3.2 Implement `pdf_select_pages` (`@tool`) — keep/reorder pages per page
      spec (covers split/delete/extract/reorder); error on out-of-range pages
- [x] 3.3 Implement `pdf_rotate` (`@tool`) — rotate pages named by a page spec by
      90/180/270; error on non-multiple-of-90 `degrees`

## 4. Content tools

- [x] 4.1 Implement `pdf_watermark` (`@tool`) — stamp a text watermark across all
      pages (PyMuPDF); return output path
- [x] 4.2 Implement `pdf_redact` (`@tool`) — find text matches and permanently
      remove them via PyMuPDF redaction annotations + `apply_redactions()`;
      return output path + match count; zero matches handled without raising
- [x] 4.3 Implement `pdf_fill_form` (`@tool`) — fill AcroForm fields from a
      field→value mapping (pypdf); report unknown field names without raising

## 5. Register the tools

- [x] 5.1 Add `- name: pdf` to `tool_groups:` in `config.yaml`
- [x] 5.2 Add one entry per tool under `tools:` with `group: pdf` and
      `use: deerflow.community.pdf.tools:<fn>` (pdf_info, pdf_extract_text,
      pdf_merge, pdf_select_pages, pdf_rotate, pdf_watermark, pdf_redact,
      pdf_fill_form)

## 6. Tests

- [x] 6.1 Add `backend/tests/test_pdf_edit_tools.py` with a fixture that builds
      small in-memory PDFs (text + a simple AcroForm) for the tests
- [x] 6.2 Test `pdf_info` / `pdf_extract_text` return page count, metadata, and
      page-range text; image-only path returns no-text without raising
- [x] 6.3 Test `pdf_merge` page count, `pdf_select_pages` subset + reorder +
      out-of-range error, and `pdf_rotate` rotation + invalid-degrees error
- [x] 6.4 Test `pdf_watermark` adds text to every page; `pdf_redact` removes
      matched text from extracted text and reports count (zero-match case);
      `pdf_fill_form` populates fields and reports unknown field names
- [x] 6.5 Test missing-input-file path returns an error string for every tool

## 7. Verify

- [x] 7.1 Restart the backend and confirm all `pdf_*` tools load (no startup
      error) via the config/reflection resolution path
- [ ] 7.2 Run a thread asking to e.g. "delete page 2 and watermark this PDF as
      DRAFT" and confirm the agent chains the tools and presents the output PDF
