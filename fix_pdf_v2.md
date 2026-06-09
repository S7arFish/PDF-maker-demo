# DevAgent Team 紧急迭代任务：PDF 生成质量与渲染引擎深度重构

## 1. 任务背景 (Context)
经过初步集成测试，系统生成的 PDF 教案在数据完整性、多模态呈现、排版美观度以及 LaTeX 公式渲染上存在严重的 5 大缺陷。
请 DevAgent 团队（重点是 Backend, Frontend 和 Typesetting Agent）立即中止原有开发，集中修复以下核心问题。

## 2. 核心缺陷与强制修复方案 (Critical Issues & Solutions)

### 🔴 缺陷 1：题目内容大面积丢失（题干留空）
* **现象：** 最终 PDF 中部分题目只有题号，题干内容完全丢失。
* **修复要求 (Orchestrator & Pedagogy Agent)：**
  必须在后端加入**数据校验中间件（Data Validation）**。在组装最终 JSON 数据发给排版引擎前，严格校验每一道题的 `question_text` 是否为空。如果是网络爬取或 OCR 导致的丢失，需触发重试机制或输出明确的错误日志，绝不能将空数据传入 PDF 模板。

### 🔴 缺陷 2：原图丢失与辅助线图片缺失
* **现象：** 题目写着“如图”，但没有原图；解析需要辅助线，但没有任何图片输出。
* **修复要求 (Vision & Geometry Agent)：**
  1. **原图保留：** OCR 解析必须使用多模态大模型的 Bounding Box 定位能力，或结合 OpenCV 自动裁剪题目原图，并在 JSON 数据中强制写入 `original_image_path`。
  2. **辅助线生成：** 废弃让大模型“口述”画图的逻辑。Geometry Agent 必须调用 Python 的 `matplotlib`、`opencv` 或生成 TikZ 代码，读取 `original_image_path`，在原图坐标上绘制红色虚线，并将新生成的图片路径存入 `solution_image_path`。
  3. **模板注入：** HTML 模板必须动态解析这些图片路径并用 `<img src="..." class="math-figure">` 渲染出来。

### 🔴 缺陷 3：排版极其杂乱，缺乏美感
* **现象：** 文本堆砌，解题步骤挤在一起；A/B/C/D 选项未对齐；题目和解析经常被分页拦腰截断。
* **修复要求 (Typesetting Agent - CSS 优化)：**
  引入现代化的教案 CSS 排版方案：
  1. **选项对齐：** 将选择题选项包裹在 `<div class="options-grid">` 中，使用 `display: grid; grid-template-columns: repeat(4, 1fr);` 确保 A,B,C,D 完美对齐。
  2. **防断页：** 对单道题目的容器盒子赋予 CSS 属性 `page-break-inside: avoid;`，绝对禁止在题目中间跨页。
  3. **视觉层级与卡片化：** - “题目”使用加粗无衬线字体。
     - “知识点”和“解析”模块需采用浅灰色圆角背景框（如 `background-color: #f8f9fa; border-radius: 8px; padding: 10px;`）进行视觉隔离。
     - 解题过程必须渲染为有序列表 `<ol>`，严禁将所有步骤揉成一段纯文本。

### 🔴 缺陷 4：LaTeX 公式严重乱码与转义失败
* **现象：** PDF 中出现类似 `\overrightarrowBA`、`\frac7√(10)`、`\bigvee(9+I)` 这种人类无法阅读的乱码。
* **修复要求 (Backend & Typesetting Agent)：**
  1. **大模型 Prompt 强约束：** 强制要求大模型输出规范的 LaTeX。例如，分数必须是 `\frac{a}{b}` 而不是 `\frac a b`；根号必须是 `\sqrt{x}` 不能用 `\bigvee` 代替；向量必须是 `\overrightarrow{BA}` 不能漏掉大括号。
  2. **转义修复（AST 解析）：** 后端 Python 在处理 LLM 输出的字符串时，反斜杠 `\` 极其容易被转义吞噬（比如变成换行或制表符）。必须使用 `r-string`（原始字符串）处理逻辑，或在 Markdown 转 HTML 时，配置 `MathJax` 忽略对 `$` 包裹内容的错误转义。
  3. **前端渲染：** 确保 Puppeteer/WeasyPrint 渲染引擎加载完毕 MathJax (配置为 `tex-chtml` 或 `tex-svg` 模式) 并**等待公式渲染完成后**再触发 PDF 打印。

## 3. 执行任务路线 (Action Plan)
请 Team 阅读完毕后，无需解释，直接开始执行并输出以下产物：
1. **步骤一：** 请 Backend Engineer 输出优化后的 `Pedagogy Agent` Prompt（解决格式和严格 LaTeX 约束）。
2. **步骤二：** 请 Typesetting Agent / Frontend Engineer 提供一份全新的、美观的 `template.html`（内含上述要求的 Grid 对齐、卡片化、防跨页 CSS 及 MathJax 注入代码）。
3. **步骤三：** 请 Backend Engineer 提供处理多模态图片路径与 Python 绘制辅助线的核心代码片段。

请确认收到，并直接输出**步骤一**的内容。
