## Why

智能体生成的研究报告、知识库、表格等成果以 Markdown / Word / Excel / PPT 形式存放在 `/mnt/user-data/outputs`，用户拿到后往往还要自己转成可分发、可打印的 PDF。现已有一份成熟的 WeasyPrint Markdown→PDF 脚本（A4 排版、页码、表格/引用样式、中文字体），但它是硬编码路径的一次性脚本。把「文档转 PDF」沉淀为一个内置工具，让智能体产出文档后能一步生成 PDF，覆盖常见办公格式。

## What Changes

- 新增社区工具 `convert_to_pdf`（`deerflow.community.convert_to_pdf`）：输入沙箱内文档的虚拟路径，**按扩展名自动路由**到对应引擎，输出 PDF 并返回 JSON 状态。
  - `.md` / `.markdown` → `markdown` + **WeasyPrint**，套用内置默认 CSS 主题（A4、页眉页脚页码、标题/表格/引用/代码样式、中文字体），支持可选标题与自定义 CSS 覆盖。
  - `.docx` / `.xlsx` / `.pptx` 及 LibreOffice 支持的其它格式（odt/ods/odp/rtf/csv/html…）→ **LibreOffice headless**（`soffice --headless --convert-to pdf`），高保真转换。
- 复用现有 PDF 工具的沙箱路径解析与错误处理范式（`/mnt/user-data` 虚拟路径、出错返回 JSON 而非抛异常）；输出默认写回同目录同名 `.pdf`，可指定输出路径。
- 在 `config.yaml` 注册该工具（归入 `pdf` 工具组）。
- 新增 Python 依赖 `weasyprint`、`markdown`；在后端 Dockerfile 补装 WeasyPrint 系统库（pango/cairo 等）、中文字体（Noto Sans CJK）与 **LibreOffice**。
- 同步更新 README.md 与 CLAUDE.md。

## Capabilities

### New Capabilities
- `convert-to-pdf`: 将 Markdown 及 Office 文档（Word/Excel/PPT 等）渲染为 PDF 的沙箱工具，覆盖按格式路由、双引擎转换、路径校验、默认样式、中文字体、错误反馈等行为。

### Modified Capabilities
<!-- 无既有 spec 的需求级变更 -->

## Impact

- **变更层**：Harness 层（`deerflow.*`），不涉及 App 层，遵守 deerflow 不依赖 app 的方向。
- **新增代码**：`backend/packages/harness/deerflow/community/convert_to_pdf/{__init__.py,tools.py}`；测试 `backend/tests/test_convert_to_pdf_tool.py`。
- **依赖**：`packages/harness/pyproject.toml` 增加 `weasyprint`、`markdown`；`backend/Dockerfile` 增加 WeasyPrint 系统库、CJK 字体、LibreOffice（镜像增约 400–600MB，需重建）。
- **配置**：`config.yaml` 新增一条 `tools` 注册项。
- **文档**：README.md、CLAUDE.md。

## Non-goals

- 不做 PDF 反向编辑/合并/拆分（已由现有 `pdf` 工具组覆盖）。
- 不内置多套可切换主题，也不在工具内做内容生成或翻译，仅负责渲染转换。
- Office 转换的版式完全由 LibreOffice 决定，不针对单一格式做像素级微调。
