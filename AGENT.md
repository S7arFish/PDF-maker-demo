# AI 初中数学教案生成系统 — AGENT.md

> 基于 Multi-Agent 流水线的初中数学学案 PDF 自动生成服务

## 项目概述

本系统通过 6 个 AI Agent 协作，自动生成排版精美的初中数学学案 PDF：

1. 用户输入知识点（如"勾股定理"）、年级、难度、题数
2. 系统自动检索真题 → AI 解题 → 画几何图 → 排版输出 PDF
3. 全程实时显示进度，支持在线预览和下载

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | FastAPI + Uvicorn |
| Agent 编排 | LangGraph（有向图状态机） |
| LLM | 支持 6 家：Anthropic、OpenAI、DeepSeek、Ollama、Google Gemini、小米 MiMo |
| LLM 抽象层 | LangChain（langchain-core + 各 provider 包） |
| OCR | Mathpix API |
| 联网搜索 | Tavily Search API |
| 向量检索 | ChromaDB + sentence-transformers |
| 几何绘图 | Matplotlib + NumPy + SymPy + Shapely |
| PDF 生成 | WeasyPrint（HTML+CSS → PDF）+ Jinja2 |
| 前端 | React 19 + TypeScript + Vite 8 + Ant Design 6 |
| 通信 | REST API + SSE（实时进度推送） |

## 架构：6-Agent 流水线

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│  Orchestrator│────▶│  Retrieval   │────▶│   Pedagogy   │
│  (中控调度)   │     │  / OCR       │     │  (教研解题)   │
└─────────────┘     └──────────────┘     └──────────────┘
                                                │
                           ┌────────────────────┘
                           ▼
                    ┌──────────────┐     ┌──────────────┐
                    │   Geometry   │────▶│  Typesetting  │
                    │  (几何绘图)   │     │  (排版输出)    │
                    └──────────────┘     └──────────────┘
                                               │
                                               ▼
                                          PDF 文件输出
```

### Agent 详情

#### 1. Orchestrator (`backend/agents/orchestrator.py`)
- **职责**：解析用户意图，确定数据来源模式（web/local_db/ocr），用 LLM 优化搜索关键词
- **输入**：用户表单参数（grade, topic, difficulty, mode）
- **输出**：data_source, search_keywords
- **超时**：30s

#### 2. Retrieval (`backend/agents/retrieval.py`)
- **职责**：从网上搜索或本地向量库检索真题，用 LLM 提取结构化题目数据
- **数据源**：Tavily API（联网）/ ChromaDB（本地 RAG）
- **输出**：raw_questions（JSON 数组）
- **超时**：60s

#### 3. OCR (`backend/agents/ocr.py`)
- **职责**：调用 Mathpix OCR 识别上传的试卷图片/PDF，解析为结构化题目
- **触发条件**：仅当 mode=ocr_upload 时激活
- **输出**：raw_questions
- **超时**：60s

#### 4. Pedagogy (`backend/agents/pedagogy.py`)
- **职责**：按知识点分类题目，生成分步解题过程（含 LaTeX 公式），标记需要画图和辅助线的题
- **输入**：raw_questions
- **输出**：structured questions（含 solution, answer, has_figure, has_auxiliary_lines）
- **超时**：120s（生成详细解题步骤较慢）

#### 5. Geometry (`backend/agents/geometry.py`)
- **职责**：为标记为 has_figure 的题目生成几何图形（含辅助线）
- **流程**：LLM 生成坐标 JSON → Matplotlib 绘图引擎渲染 PNG
- **输出**：figure_path, aux_figure_path
- **超时**：60s
- **容错**：4 级 JSON 提取策略（代码块 → 最外层 {} → 清理尾逗号 → 修复引号）

#### 6. Typesetting (`backend/agents/typesetting.py`)
- **职责**：可选分析参考 PDF 模板风格，渲染 HTML 模板，生成最终 PDF
- **工具**：Jinja2 模板 + WeasyPrint
- **输出**：output_pdf_path
- **超时**：30s

## 数据流

```
UserInput (前端表单)
    │
    ▼
AgentState (LangGraph 共享状态)
    ├── task_id, user_input, data_source
    ├── raw_questions          ← Retrieval/OCR 写入
    ├── questions (structured) ← Pedagogy 写入
    │   ├── stem, solution, answer, difficulty
    │   ├── has_figure, has_auxiliary_lines
    │   └── figure_path, aux_figure_path  ← Geometry 写入
    ├── style_template         ← Typesetting 写入
    ├── html_content           ← Typesetting 写入
    ├── output_pdf_path        ← Typesetting 写入
    └── progress, status, errors, messages
```

## 关键数据结构

```python
# backend/models/state.py

class AgentState(TypedDict):
    task_id: str
    user_input: dict          # {mode, grade, topic, difficulty, question_count}
    data_source: str          # "web" | "local_db" | "ocr"
    raw_questions: list[dict]
    questions: list[dict]     # structured questions
    style_template: dict
    html_content: str
    output_pdf_path: str
    progress: float
    status: str               # "pending" | "running" | "completed" | "failed"
    errors: list[str]
    messages: list[str]

class Question(TypedDict):
    id: str
    stem: str                 # 题干
    solution: str             # 解析（Markdown + LaTeX）
    answer: str               # 答案
    difficulty: str           # "easy" | "medium" | "hard"
    topic: str
    sub_topic: str
    has_figure: bool
    has_auxiliary_lines: bool
    figure_path: str          # 几何图形 PNG 路径
    aux_figure_path: str      # 含辅助线的图形路径
```

## 目录结构

```
.
├── backend/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 全局配置（Pydantic Settings + .env）
│   ├── llm_factory.py       # LLM 工厂（多 provider 支持）
│   ├── graph.py             # LangGraph 流水线定义
│   ├── models/
│   │   └── state.py         # 数据模型（AgentState, Question, StyleTemplate）
│   ├── agents/
│   │   ├── orchestrator.py  # 中控调度
│   │   ├── retrieval.py     # 题库检索
│   │   ├── ocr.py           # OCR 识别
│   │   ├── pedagogy.py      # 教研解题
│   │   ├── geometry.py      # 几何绘图
│   │   └── typesetting.py   # 排版输出
│   ├── tools/
│   │   ├── web_search.py    # Tavily 联网搜索
│   │   ├── vector_store.py  # ChromaDB 向量库
│   │   ├── ocr_parser.py    # Mathpix OCR
│   │   ├── geometry_drawer.py # Matplotlib 几何绘图引擎
│   │   └── pdf_renderer.py  # WeasyPrint PDF 渲染
│   ├── prompts/             # 各 Agent 的 Prompt 模板
│   ├── api/
│   │   ├── tasks.py         # 任务 CRUD API
│   │   ├── stream.py        # SSE 实时进度 + PDF 预览/下载
│   │   ├── upload.py        # 文件上传
│   │   └── config.py        # 配置管理 API
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx          # 主布局
│   │   ├── components/
│   │   │   ├── TaskForm.tsx       # 任务表单
│   │   │   ├── TaskProgress.tsx   # 实时进度展示
│   │   │   ├── PDFPreview.tsx     # PDF 预览
│   │   │   └── SettingsModal.tsx  # 设置弹窗（选 provider + API Key）
│   │   ├── services/api.ts  # API 客户端
│   │   └── types/index.ts   # TypeScript 类型
│   └── package.json
├── start.sh                 # macOS/Linux 一键启动
├── start.bat                # Windows 一键启动
├── start.command            # macOS 双击启动
└── 使用说明.txt
```

## LLM Provider 支持

通过 `llm_factory.py` 统一管理，所有 Agent 使用 `create_llm(temperature, max_tokens)` 工厂函数：

| Provider | 模型 | API Key | Base URL |
|----------|------|---------|----------|
| Anthropic | claude-sonnet-4-20250514 | ANTHROPIC_API_KEY | (默认) |
| OpenAI | gpt-4o | OPENAI_API_KEY | (默认) |
| DeepSeek | deepseek-chat | DEEPSEEK_API_KEY | api.deepseek.com/v1 |
| Ollama | qwen2.5:14b | 无需 Key | localhost:11434 |
| Google | gemini-2.0-flash | GOOGLE_API_KEY | (默认) |
| 小米 MiMo | mimo-v2.5-pro | MIMO_API_KEY | token-plan-cn.xiaomimimo.com/v1 |

## API 端点

| Method | Endpoint | 说明 |
|--------|----------|------|
| POST | `/api/v1/tasks` | 创建生成任务 |
| GET | `/api/v1/tasks/{id}` | 查询任务状态 |
| DELETE | `/api/v1/tasks/{id}` | 取消任务 |
| GET | `/api/v1/tasks/{id}/stream` | SSE 实时进度 |
| GET | `/api/v1/tasks/{id}/preview` | PDF 在线预览 |
| GET | `/api/v1/tasks/{id}/download` | PDF 下载 |
| POST | `/api/v1/upload/paper` | 上传试卷（OCR 模式） |
| POST | `/api/v1/upload/template` | 上传排版模板 |
| POST | `/api/v1/upload/local-db` | 导入本地题库 |
| GET | `/api/v1/config` | 获取配置（Key 脱敏） |
| PUT | `/api/v1/config` | 更新配置 |

## 运行环境要求

- Python 3.11+
- Node.js 18+
- macOS 需安装：`brew install gobject-introspection cairo pango`（WeasyPrint 依赖）

## 快速启动

```bash
# macOS：双击 start.command 或终端运行
./start.sh

# Windows：双击 start.bat
```

首次运行会引导选择 AI Provider 并输入 API Key。

## 已知限制

- 任务数据存内存（重启丢失），生产环境应换 SQLite
- 单任务串行执行
- WeasyPrint 不支持 LaTeX 渲染（已做 LaTeX → Unicode/HTML 转换）
- LLM 生成的几何 JSON 可能不标准（已做 4 级容错提取）
