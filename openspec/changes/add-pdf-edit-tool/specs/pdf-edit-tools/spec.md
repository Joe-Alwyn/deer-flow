## ADDED Requirements

### Requirement: Inspect a PDF

The system SHALL provide a `pdf_info` tool that reports a PDF's page count,
document metadata, and a short per-page text preview so the agent can plan
edits. It SHALL also provide a `pdf_extract_text` tool that returns the text of
the document or a requested page range.

#### Scenario: Report structure

- **WHEN** the agent invokes `pdf_info` with the path of a readable PDF
- **THEN** the tool returns the page count and document metadata
- **AND** the result includes a short text preview for each page

#### Scenario: Extract text for a page range

- **WHEN** the agent invokes `pdf_extract_text` with a path and a page range
  (e.g. `"2-4"`)
- **THEN** the tool returns the extracted text for those pages

#### Scenario: PDF without a text layer

- **WHEN** the agent invokes `pdf_extract_text` on a scanned/image-only PDF
- **THEN** the tool returns an empty or "no text found" result and MUST NOT raise
  an unhandled exception

### Requirement: Merge PDFs

The system SHALL provide a `pdf_merge` tool that concatenates two or more input
PDFs, in the given order, into a single output PDF written to a sandbox path.

#### Scenario: Concatenate two files

- **WHEN** the agent invokes `pdf_merge` with input paths `[a.pdf, b.pdf]` and an
  output path
- **THEN** the output PDF contains the pages of `a.pdf` followed by the pages of
  `b.pdf`
- **AND** the tool returns the output path and the resulting page count

### Requirement: Select, delete, and reorder pages

The system SHALL provide a `pdf_select_pages` tool that produces a new PDF
containing only the pages named by a 1-based page spec (e.g. `"1,3-5,8"`), in the
order given. This single operation covers splitting, extracting, deleting, and
reordering pages.

#### Scenario: Keep a subset of pages

- **WHEN** the agent invokes `pdf_select_pages` with spec `"1,3-5"` on a 10-page
  PDF
- **THEN** the output PDF contains exactly pages 1, 3, 4, and 5 in that order

#### Scenario: Reorder pages

- **WHEN** the agent invokes `pdf_select_pages` with spec `"3,1,2"` on a 3-page
  PDF
- **THEN** the output PDF contains the original pages in the order 3, 1, 2

#### Scenario: Out-of-range page

- **WHEN** the page spec references a page number greater than the document's
  page count
- **THEN** the tool returns a clear error naming the invalid page and MUST NOT
  raise an unhandled exception

### Requirement: Rotate pages

The system SHALL provide a `pdf_rotate` tool that rotates the pages named by a
page spec by a multiple of 90 degrees (90, 180, or 270) and writes the result to
a sandbox path.

#### Scenario: Rotate selected pages

- **WHEN** the agent invokes `pdf_rotate` with spec `"2"` and `degrees=90`
- **THEN** page 2 in the output PDF is rotated 90 degrees clockwise and other
  pages are unchanged

#### Scenario: Invalid rotation

- **WHEN** the agent invokes `pdf_rotate` with a `degrees` value that is not a
  multiple of 90
- **THEN** the tool returns a clear error and MUST NOT raise an unhandled
  exception

### Requirement: Watermark a PDF

The system SHALL provide a `pdf_watermark` tool that stamps a text watermark
across the pages of a PDF and writes the result to a sandbox path.

#### Scenario: Stamp a text watermark

- **WHEN** the agent invokes `pdf_watermark` with text `"CONFIDENTIAL"` and an
  output path
- **THEN** every page of the output PDF carries the watermark text
- **AND** the tool returns the output path

### Requirement: Redact text

The system SHALL provide a `pdf_redact` tool that finds occurrences of given text
and permanently removes them (not merely covers them) from the output PDF.

#### Scenario: Remove matching text

- **WHEN** the agent invokes `pdf_redact` with a search term that occurs in the
  document
- **THEN** the matched text is removed from the output PDF such that it is no
  longer present in extracted text
- **AND** the tool returns the output path and the number of matches removed

#### Scenario: No matches

- **WHEN** the search term does not occur in the document
- **THEN** the tool returns an output (or status) indicating zero matches and
  MUST NOT raise an unhandled exception

### Requirement: Fill form fields

The system SHALL provide a `pdf_fill_form` tool that fills an AcroForm PDF's
fields from a field-name→value mapping and writes the filled PDF to a sandbox
path.

#### Scenario: Fill named fields

- **WHEN** the agent invokes `pdf_fill_form` with a mapping for existing field
  names
- **THEN** the output PDF has those fields populated with the given values
- **AND** the tool returns the output path

#### Scenario: Unknown field name

- **WHEN** the mapping references a field name that does not exist in the form
- **THEN** the tool returns a clear message identifying the unknown field(s) and
  MUST NOT raise an unhandled exception

### Requirement: Tool registration and availability

The PDF tools SHALL be registered in `config.yaml` under a `pdf` tool group and
be available to the lead agent and to subagents that inherit the tool set. Each
tool SHALL read inputs from and write outputs to sandbox virtual paths and
return a machine-parseable status (or a clear error string) rather than raising.

#### Scenario: Tools are discoverable after startup

- **WHEN** the backend starts with the `pdf` tool entries present under `tools:`
- **THEN** the PDF tools appear in the agent's available tools and can be invoked
  during a run

#### Scenario: Missing input file

- **WHEN** any PDF tool is invoked with an input path that does not exist
- **THEN** the tool returns a clear error string and MUST NOT raise an unhandled
  exception
