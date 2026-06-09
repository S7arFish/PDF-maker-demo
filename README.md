# 🎓 AI 初中数学教案生成系统

基于 Multi-Agent 流水线的初中数学学案 PDF 自动生成系统。用户指定知识点/上传试卷，系统自动检索真题、生成解析、绘制几何图形（含辅助线），并输出排版精美的 PDF 学案。**一键启动，开箱即用。**

## ✨ 核心功能

| 功能 | 说明 |
|---|---|
| **三种数据源** | 联网搜索真题 / 本地题库 RAG 检索 / 上传试卷 OCR 解析 |
| **多 LLM 支持** | 支持 6 家：Anthropic、OpenAI、DeepSeek、Ollama、Google Gemini、小米 MiMo + 自定义 OpenAI 兼容提供商 |
| **智能教研** | 按知识点分类、生成完整解析与答案、标记辅助线需求 |
| **几何绘图** | 自动生成几何图形（三角形/四边形/圆），支持辅助线叠加、直角/等边标记 |
| **实时进度** | SSE 流式推送 6 个 Agent 的执行进度，支持取消任务 |
| **可视化配置** | 前端设置页面一键切换 AI 提供商、填写 API Key，无需手动编辑文件 |
| **一键启动** | 自动检测环境 → 引导配置 → 安装依赖 → 启动前后端 → 打开浏览器 |

## 🏗️ 系统架构

```
用户浏览器 (React 19 + Ant Design 6)
        │ HTTP / SSE
        ▼
   FastAPI Server
        │
        ▼
   LangGraph 有向图编排
   ┌─────────────────────────────────────────────┐
   │ Orchestrator → Retrieval/OCR → Pedagogy      │
   │                     → Geometry → Typesetting  │
   └─────────────────────────────────────────────┘
        │         │           │          │
        ▼         ▼           ▼          ▼
  LLM Factory  Tavily    Matplotlib   WeasyPrint
  (6+ 厂商)   Mathpix    Shapely      Jinja2
              ChromaDB
```

### 6-Agent 流水线

| Agent | 职责 | 输出 |
| --- | --- | --- |
| **Orchestrator** 中控调度 | 解析用户意图，确定数据来源模式，优化搜索关键词 | `data_source`, `search_keywords` |
| **Retrieval** 题库检索 | 从 Tavily 联网搜索或 ChromaDB 本地 RAG 检索真题 | `raw_questions` |
| **OCR** 试卷识别 | Mathpix OCR 识别上传的试卷图片/PDF | `raw_questions` |
| **Pedagogy** 教研解题 | 按知识点分类题目，生成分步解题过程（含 LaTeX），标记需画图和辅助线 | `questions` (structured) |
| **Geometry** 几何绘图 | 为标记的题目生成几何图形（Matplotlib + Shapely），含辅助线 | `figure_path` |
| **Typesetting** 排版输出 | 分析参考模板风格，渲染 Jinja2 模板，WeasyPrint 生成 PDF | `output_pdf_path` |

## 📁 项目结构

```
.
├── backend/                     # Python 后端
│   ├── main.py                  # FastAPI 入口
│   ├── config.py                # 全局配置（Pydantic Settings + .env）
│   ├── llm_factory.py           # LLM 工厂（多 provider 统一抽象）
│   ├── graph.py                 # LangGraph 图编排
│   ├── requirements.txt         # Python 依赖
│   ├── agents/                  # 6 个 Agent
│   │   ├── orchestrator.py      # 🎯 中控调度
│   │   ├── retrieval.py         # 📚 题库检索
│   │   ├── ocr.py               # 🔍 试卷 OCR
│   │   ├── pedagogy.py          # 📖 教研编排
│   │   ├── geometry.py          # 📐 几何图形
│   │   └── typesetting.py       # 🖨️ 排版 PDF
│   ├── api/                     # API 路由
│   │   ├── tasks.py             # 任务 CRUD
│   │   ├── upload.py            # 文件上传
│   │   ├── stream.py            # SSE 流式推送
│   │   └── config.py            # 配置管理（读写 .env）
│   ├── models/                  # 数据模型
│   │   └── state.py             # AgentState / Question / StyleTemplate
│   ├── prompts/                 # Prompt 模板
│   ├── tools/                   # 工具函数
│   │   ├── web_search.py        # Tavily 联网搜索
│   │   ├── vector_store.py      # ChromaDB 本地 RAG
│   │   ├── ocr_parser.py        # Mathpix OCR
│   │   ├── geometry_drawer.py   # Matplotlib 几何绘图引擎
│   │   └── pdf_renderer.py      # WeasyPrint HTML→PDF
│   └── tests/                   # 测试
│
├── frontend/                    # React 前端
│   ├── src/
│   │   ├── App.tsx              # 主布局
│   │   ├── components/
│   │   │   ├── TaskForm.tsx     # 任务创建表单（年级/知识点/难度/题数）
│   │   │   ├── TaskProgress.tsx # 实时进度展示
│   │   │   ├── PDFPreview.tsx   # PDF 在线预览
│   │   │   └── SettingsModal.tsx # 设置弹窗（选 provider + API Key + 高级参数）
│   │   ├── services/api.ts      # API 客户端
│   │   └── types/index.ts       # TypeScript 类型
│   ├── vite.config.ts           # Vite 配置（含 API 代理）
│   └── package.json
│
├── data/                        # 运行时数据（自动创建）
│   ├── uploads/                 # 上传文件
│   ├── templates/               # 风格模板
│   ├── vectors/                 # ChromaDB 持久化
│   └── output/                  # 生成的 PDF
│
├── start.sh                     # macOS/Linux 一键启动
├── start.command                # macOS 双击启动
├── start.bat                    # Windows 一键启动
├── AGENT.md                     # 开发者文档
├── product_requirements.md      # 产品需求文档
└── 使用说明.txt                  # 用户使用指南
```

## 🚀 快速开始

### 环境要求

| 依赖 | 版本 | 说明 |
|---|---|---|
| Python | 3.11+ | 后端运行环境 |
| Node.js | 18+ | 前端构建 |
| npm | — | 随 Node.js 一起安装 |

> **macOS 用户**：如果遇到 WeasyPrint 相关报错，需安装系统库：
>
> ```bash
> brew install gobject-introspection cairo pango
> ```

### 一键启动

**不需要手动配置前后端！** 启动脚本会自动完成所有步骤：

- ✅ 检查 Python / Node.js 环境
- ✅ 引导选择 AI 提供商并输入 API Key（首次运行）
- ✅ 自动创建虚拟环境并安装依赖
- ✅ 同时启动前后端服务
- ✅ 自动打开浏览器

```bash
# macOS / Linux — 终端运行
./start.sh

# macOS — 直接双击 Finder 中的 start.command
```

```bat
rem Windows — 双击 start.bat
```

启动后访问 <http://localhost:5173>，后端 API 文档访问 <http://localhost:8000/docs>。

### 首次配置向导

首次运行时会逐步引导：

1. **选择 AI 提供商**：Anthropic / OpenAI / DeepSeek / Ollama / Google Gemini / 小米 MiMo
2. **输入对应 API Key**（Ollama 本地模型无需 Key）
3. **可选：Tavily Key**（联网搜题）、**Mathpix Key**（OCR 识别试卷）

之后也可随时在网页右上角 ⚙️ **系统设置** 中修改配置，无需重启服务。

### 使用流程

1. 打开浏览器访问 <http://localhost:5173>
2. 选择数据获取方式（联网搜索 / 本地题库 / 上传试卷）
3. 填写年级、知识点、难度、**题目数量（3-40 道）**
4. （可选）上传排版参考 PDF 模板
5. 点击「开始生成教案」
6. 实时查看 6 个 Agent 的执行进度
7. 完成后在线预览或下载 PDF

## 🔧 技术栈

| 层级 | 技术 |
| --- | --- |
| 前端 | React 19 + TypeScript + Vite 8 + Ant Design 6 |
| 后端框架 | FastAPI + Uvicorn（async + SSE） |
| Multi-Agent | LangGraph（有向图状态机） |
| LLM 抽象层 | LangChain + 自研 LLM Factory（6 厂商 + 自定义兼容） |
| 联网搜索 | Tavily Search API |
| 本地 RAG | ChromaDB + sentence-transformers |
| OCR | Mathpix API |
| 几何绘图 | Matplotlib + NumPy + SymPy + Shapely |
| PDF 生成 | WeasyPrint（HTML+CSS → PDF）+ Jinja2 |

### LLM 提供商支持

通过 `llm_factory.py` 统一管理，支持在前端设置中一键切换：

| Provider | 默认模型 | API Key | 免费？ |
| --- | --- | --- | --- |
| Anthropic | claude-sonnet-4-20250514 | ANTHROPIC_API_KEY | ❌ |
| OpenAI | gpt-4o | OPENAI_API_KEY | ❌ |
| DeepSeek | deepseek-chat | DEEPSEEK_API_KEY | ❌ |
| Ollama | qwen2.5:14b | 无需 Key | ✅ |
| Google | gemini-2.0-flash | GOOGLE_API_KEY | ❌ |
| 小米 MiMo | mimo-v2.5-pro | MIMO_API_KEY | ❌ |
| **自定义** | 任意 | 自定义 Key | — |

> 自定义提供商兼容所有 OpenAI 格式 API（如中转站、私有部署），只需提供 Base URL + API Key。

## 📡 API 接口速查

| Method | Endpoint | 说明 |
|---|---|---|
| `POST` | `/api/v1/tasks` | 创建生成任务 |
| `GET` | `/api/v1/tasks/{id}` | 查询任务状态 |
| `DELETE` | `/api/v1/tasks/{id}` | 取消任务 |
| `GET` | `/api/v1/tasks/{id}/stream` | SSE 实时进度 |
| `GET` | `/api/v1/tasks/{id}/preview` | PDF 在线预览 |
| `GET` | `/api/v1/tasks/{id}/download` | 下载 PDF |
| `POST` | `/api/v1/upload/paper` | 上传试卷（OCR 模式） |
| `POST` | `/api/v1/upload/template` | 上传排版模板 |
| `POST` | `/api/v1/upload/local-db` | 导入本地题库 |
| `GET` | `/api/v1/config` | 获取当前配置（Key 脱敏） |
| `PUT` | `/api/v1/config` | 更新配置（热更新，无需重启） |

## 🧪 运行测试

```bash
cd backend

# 运行所有测试
python -m pytest tests/ -v

# 仅运行几何绘图测试
python -m pytest tests/test_geometry.py -v

# 仅运行 PDF 渲染测试
python -m pytest tests/test_pdf_renderer.py -v

# 仅运行 Agent 单元测试
python -m pytest tests/test_agents.py -v

# 仅运行 API 集成测试
python -m pytest tests/test_integration.py -v
```

## ⚠️ 已知限制

1. **WeasyPrint 字体**：Linux 服务器需手动安装中文字体（`fonts-wqy-zenhei`）
2. **Mathpix 配额**：免费版有每月调用次数限制
3. **内存存储**：任务数据存储在内存中，重启后丢失（生产环境建议换 SQLite/Redis）
4. **单任务串行**：初期为单任务串行执行（可通过 asyncio + 队列扩展）
5. **LaTeX 渲染**：WeasyPrint 不直接支持 LaTeX，已做 LaTeX → Unicode/HTML 转换

## 📄 License

MIT
