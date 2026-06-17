# convert-to-pdf

## Purpose

Provide the agent with a `convert_to_pdf` tool that converts documents living
under the `/mnt/user-data` sandbox into PDF — rendering Markdown via WeasyPrint
(with a built-in CSS theme and Chinese-font support) and Office formats via
LibreOffice headless — while returning structured JSON status and surfacing
expected failures as JSON errors rather than raising.

## Requirements

### Requirement: 按文件扩展名自动路由转换引擎

工具 `convert_to_pdf` SHALL 接收一个位于 `/mnt/user-data` 下的输入文档虚拟路径，并根据其扩展名自动选择转换引擎：`.md` / `.markdown` 走 WeasyPrint，`.docx` / `.xlsx` / `.pptx` 等 Office 及 LibreOffice 支持的格式走 LibreOffice headless。

#### Scenario: Markdown 文件路由到 WeasyPrint
- **WHEN** 输入路径以 `.md` 或 `.markdown` 结尾
- **THEN** 工具使用 `markdown` + WeasyPrint 渲染，并套用内置默认 CSS 主题

#### Scenario: Office 文件路由到 LibreOffice
- **WHEN** 输入路径以 `.docx`、`.xlsx` 或 `.pptx` 结尾
- **THEN** 工具调用 LibreOffice headless 转换为 PDF

#### Scenario: 不支持的扩展名
- **WHEN** 输入扩展名既不属于 Markdown 也不属于 LibreOffice 支持的格式
- **THEN** 工具返回 JSON 错误，说明不支持该格式并列出支持的格式，且不抛出异常

### Requirement: 输出路径解析与默认值

工具 SHALL 允许调用方指定输出 PDF 的虚拟路径；未指定时 SHALL 默认写入与输入文件同目录、同名的 `.pdf` 文件。所有输入与输出路径 MUST 经过沙箱路径校验，只允许落在 `/mnt/user-data` 允许写入的目录内。

#### Scenario: 使用默认输出路径
- **WHEN** 调用方只提供输入路径 `/mnt/user-data/outputs/report.md` 且未指定输出
- **THEN** 工具生成 `/mnt/user-data/outputs/report.pdf` 并在结果中返回该路径

#### Scenario: 指定输出路径
- **WHEN** 调用方提供合法的输出虚拟路径
- **THEN** 工具按该路径写入 PDF

#### Scenario: 非法路径被拒绝
- **WHEN** 输入或输出路径越出 `/mnt/user-data` 允许范围
- **THEN** 工具返回 JSON 错误且不写入任何文件

### Requirement: Markdown 渲染样式与中文支持

Markdown 转换 SHALL 启用 `tables`、`fenced_code`、`toc`、`attr_list` 扩展，套用内置默认 CSS 主题（A4 页面、页脚页码、标题/表格/引用/代码样式），并使用中文字体（Noto Sans CJK）确保中文正常渲染。工具 SHOULD 允许调用方传入可选的文档标题与自定义 CSS 以覆盖默认样式。

#### Scenario: 中文内容正确渲染
- **WHEN** 输入 Markdown 含中文标题与表格
- **THEN** 生成的 PDF 中文显示正常、不出现方框或乱码

#### Scenario: 自定义标题与样式
- **WHEN** 调用方传入标题或自定义 CSS
- **THEN** 生成的 PDF 使用所提供的标题与样式

### Requirement: 错误以 JSON 返回而非抛出

工具的所有可预期失败（文件不存在、格式不支持、转换引擎执行失败等）MUST 以 JSON 错误字符串返回，且错误信息中的本地宿主机绝对路径 MUST 被屏蔽，使一次失败不会中断智能体的运行。

#### Scenario: 输入文件不存在
- **WHEN** 输入虚拟路径指向不存在的文件
- **THEN** 工具返回 JSON 错误说明文件未找到，且不抛出异常

#### Scenario: LibreOffice 转换失败
- **WHEN** LibreOffice 进程返回非零退出码或超时
- **THEN** 工具返回 JSON 错误并屏蔽其中的宿主机绝对路径

### Requirement: 成功结果返回结构化状态

转换成功时工具 SHALL 返回 JSON 状态，至少包含输出 PDF 的虚拟路径、文件大小、所用引擎。

#### Scenario: 转换成功
- **WHEN** 文档成功转换为 PDF
- **THEN** 返回的 JSON 含 `output_path`、`size`（或等价字段）与 `engine` 字段
