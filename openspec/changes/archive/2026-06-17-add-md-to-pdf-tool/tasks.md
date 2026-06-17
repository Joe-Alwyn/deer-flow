## 1. 依赖与脚手架

- [x] 1.1 在 `backend/packages/harness/pyproject.toml` 增加 `weasyprint`、`markdown` 依赖，执行 `uv sync` 并验证可 import
- [x] 1.2 创建模块目录 `backend/packages/harness/deerflow/community/convert_to_pdf/`，含 `__init__.py`（导出 `convert_to_pdf_tool`）与空 `tools.py`

## 2. Markdown → PDF（WeasyPrint）

- [x] 2.1 先写测试 `tests/test_convert_to_pdf_tool.py`：用 `_FakeRuntime` + 临时目录，断言 `.md`（含中文标题与表格）转换成功、生成同名 `.pdf`、返回 JSON 含 `output_path/size/engine`
- [x] 2.2 在 `tools.py` 实现纯宿主机路径辅助函数 `_md_to_pdf(input_host, output_host, title, custom_css)`：内置默认 CSS 主题（移植用户脚本的 @page/页码/表格/引用/代码样式），启用 `tables/fenced_code/toc/attr_list` 扩展
- [x] 2.3 补测试：自定义 `title`、自定义 `custom_css` 覆盖默认样式的场景

## 3. Office → PDF（LibreOffice headless）

- [x] 3.1 先写测试：`.docx/.xlsx/.pptx` 路由到 LibreOffice（缺 `soffice` 时 mock/skip）；断言不支持扩展名返回 JSON 错误并列出支持格式
- [x] 3.2 实现 `_office_to_pdf(input_host, output_host)`：用独立临时 `UserInstallation` profile 调 `soffice --headless --convert-to pdf --outdir`，带超时，产物移动到目标路径；非零退出码/超时/缺 soffice 转 JSON 错误
- [x] 3.3 补测试：LibreOffice 进程失败（mock 非零退出码/超时）时返回 JSON 错误且屏蔽宿主机绝对路径

## 4. 工具包装与路由

- [x] 4.1 实现 `@tool` 包装器 `convert_to_pdf_tool(runtime, input_path, output_path="", title="", custom_css="")`：复用 `pdf` 工具的 `_resolve_path`/路径校验/`mask_local_paths_in_output`/JSON 错误范式；按扩展名 `_dispatch` 路由
- [x] 4.2 先写/补测试：默认输出路径（同目录同名 `.pdf`）、指定输出路径、越界路径被拒绝、输入文件不存在等场景全部覆盖

## 5. 配置与 Docker

- [x] 5.1 在根 `config.yaml` 的 `tools` 增加 `convert_to_pdf`（`group: pdf`，`use: deerflow.community.convert_to_pdf.tools:convert_to_pdf_tool`）；确认无需 bump `config_version`
- [x] 5.2 修改 `backend/Dockerfile`：安装 WeasyPrint 运行时系统库（libpango/cairo/gdk-pixbuf）、中文字体 `fonts-noto-cjk`、LibreOffice（精简组件）
- [x] 5.3 重建镜像并在容器内端到端验证：Markdown（中文）与一份 `.docx`/`.xlsx` 均成功生成 PDF

## 6. 收尾

- [x] 6.1 运行 `make lint` 与 `make test`（含新测试文件）全部通过
- [x] 6.2 同步更新 README.md 与 CLAUDE.md（社区工具列表、`pdf` 工具组说明、新依赖与 Docker 系统库）
