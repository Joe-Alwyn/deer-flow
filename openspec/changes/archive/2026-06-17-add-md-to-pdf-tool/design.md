## Context

DeerFlow 智能体常把成果写入 `/mnt/user-data/outputs`（Markdown 报告、Word/Excel/PPT 文档），用户需要 PDF 以便分发与打印。社区工具体系（`deerflow.community.*`）已有成熟的 `pdf` 工具组作为范式：纯宿主机路径的 `_helper` 函数承载逻辑，`@tool` 包装器只负责解析 `/mnt/user-data` 虚拟路径并委派，出错返回 JSON 而非抛异常。本设计在该范式上新增一个统一的 `convert_to_pdf` 工具。

约束：Harness 层（`deerflow.*`），不得 import `app.*`；Python 3.12 + ruff（行宽 240）；TDD 强制；事件循环上的阻塞 IO 需在执行器/线程中运行。

## Goals / Non-Goals

**Goals:**
- 单一工具 `convert_to_pdf`，按扩展名自动路由：Markdown→WeasyPrint，Office→LibreOffice headless。
- 复用 `pdf` 工具组的沙箱路径解析、路径屏蔽、JSON 错误返回范式。
- Markdown 渲染内置专业 CSS 主题 + 中文字体，支持标题/自定义 CSS 覆盖。
- 覆盖单元测试，纳入 CI。

**Non-Goals:**
- 不做 PDF 反向编辑（归 `pdf` 工具组）；不内置多主题；不针对单一 Office 格式做像素级版式微调。

## Decisions

**D1：单一工具按扩展名路由（而非多工具）。** 依用户选择，智能体只需记一个 `convert_to_pdf`，降低工具数量与触发歧义。内部 `_dispatch(ext)` 决定走哪条引擎；不支持的扩展名返回 JSON 错误并列出支持格式。

**D2：双引擎。** Markdown 用 `markdown` + WeasyPrint，保留用户脚本中 `@page` 页码、表格/引用等丰富 CSS 控制力；Office 用 LibreOffice headless，一套引擎高保真覆盖 docx/xlsx/pptx 及 odt/ods/odp/rtf/csv/html 等（“越多越好”由 LibreOffice 天然支持）。备选 `python-docx/openpyxl→HTML→WeasyPrint` 因丢失合并单元格、图表、版式而否决。

**D3：LibreOffice 调用方式。** 通过 `subprocess.run(["soffice","--headless","--convert-to","pdf","--outdir",tmpdir, input], timeout=…)` 实现；为每次调用分配独立的 `-env:UserInstallation=file://<临时 profile>`，规避 LibreOffice 单实例锁导致的并发失败；转换产物再移动/重命名到目标虚拟路径。失败（非零退出码/超时）转为 JSON 错误。

**D4：同步实现，沿用 `pdf` 工具范式。** `@tool` 函数签名 `def convert_to_pdf(runtime: Runtime, input_path: str, output_path: str = "", title: str = "", custom_css: str = "") -> str`，为同步函数；LangChain 在异步图中默认用线程执行器运行同步工具，故 WeasyPrint/LibreOffice 的阻塞调用不会阻塞事件循环——与现有 `pdf` 工具一致，无需手写 `to_thread`。逻辑放在可单测的 `_md_to_pdf` / `_office_to_pdf` 宿主机路径辅助函数中。

**D5：配置与生效方式。** 在 `config.yaml` 的 `tools` 增加一条 `convert_to_pdf`（`group: pdf`，`use: deerflow.community.convert_to_pdf.tools:convert_to_pdf_tool`）。这是用户配置项、非 schema 变更，**无需 bump `config_version`**；`tools[*]` 属热重载字段，下一条消息即生效。但新模块、新 Python 依赖与 Dockerfile 系统库变更**需要重建镜像并重启容器**才能在 Docker 部署中可用。

**D6：对智能体行为的影响。** 仅新增一个工具，**不改动中间件链顺序，也不改动 ThreadState**；工具经 `get_available_tools` 的既有 config 路径加载。

## Risks / Trade-offs

- **镜像膨胀（LibreOffice 约 +400–600MB）** → 接受，作为高保真 Office 转换的代价；用 `libreoffice-nogui` 等精简包，仅装 writer/calc/impress 所需组件。
- **中文方框/乱码（缺 CJK 字体）** → Dockerfile 安装 `fonts-noto-cjk`，CSS 字体栈以 Noto Sans CJK 兜底；测试用例断言中文渲染。
- **WeasyPrint 缺系统库（pango/cairo）导致 import 失败** → Dockerfile 补装 `libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0` 等运行时库；CI 单测覆盖 import 与最小渲染。
- **LibreOffice 并发单实例锁/僵尸进程** → 每次独立 profile 目录 + `timeout` + 用完清理临时目录。
- **本地（非 Docker）开发缺 LibreOffice** → Office 路径在缺失 `soffice` 时返回清晰 JSON 错误（提示安装），Markdown 路径仍可用；单测对 Office 路径用 mock/skip 处理。

## Migration Plan

1. 加 Python 依赖并 `uv sync`；本地验证 Markdown 路径。
2. 改 Dockerfile（系统库 + 字体 + LibreOffice），重建镜像，容器内验证两条路径。
3. 注册 `config.yaml`，更新 README/CLAUDE。
- 回滚：移除 `config.yaml` 注册项即可停用工具；依赖与 Dockerfile 变更可独立还原。

## Open Questions

- LibreOffice 是否需要支持密码保护文档 / 指定页面范围——本期默认不支持，按需再扩展参数。
