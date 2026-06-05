# 🎓 AI 初中数学教案生成系统

基于 Multi-Agent 的初中数学学案 PDF 自动生成系统。用户指定知识点/上传试卷，系统自动检索真题、生成解析、绘制几何图形（含辅助线），并输出排版精美的 PDF 学案。

## ✨ 核心功能

| 功能 | 说明 |
|---|---|
| **三种数据源** | 联网搜索真题 / 本地题库 RAG 检索 / 上传试卷 OCR 解析 |
| **智能教研** | 按知识点分类、生成完整解析与答案、标记辅助线需求 |
| **几何绘图** | 自动生成几何图形（三角形/四边形/圆），支持辅助线叠加、直角/等边标记 |
| **风格克隆** | 分析参考模板的排版风格，克隆字体/间距/页眉页脚，输出统一风格 PDF |
| **实时进度** | SSE 流式推送 6 个 Agent 的执行进度，支持取消任务 |

## 🏗️ 系统架构

```
用户浏览器 (React + Ant Design)
        │ HTTP / SSE
        ▼
   FastAPI Server
        │
        ▼
   LangGraph 有向图编排
   ┌─────────────────────────────────────────────┐
   │ Orchestrator → Retrieval/OCR → Pedagogy     │
   │                     → Geometry → Typesetting │
   └─────────────────────────────────────────────┘
        │         │           │          │
        ▼         ▼           ▼          ▼
   Claude API  Tavily    Matplotlib   WeasyPrint
              Mathpix    Shapely      Jinja2
              ChromaDB
```

## 📁 项目结构

```
math-lesson-generator/
├── backend/                     # Python 后端
│   ├── main.py                  # FastAPI 入口
│   ├── config.py                # 全局配置（.env 加载）
│   ├── graph.py                 # LangGraph 图编排
│   ├── requirements.txt         # Python 依赖
│   ├── .env.example             # API Key 模板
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
│   │   └── stream.py            # SSE 流式推送
│   ├── models/                  # 数据模型
│   │   └── state.py             # AgentState / Question / StyleTemplate
│   ├── prompts/                 # Prompt 模板
│   ├── tools/                   # 工具函数
│   │   ├── web_search.py        # Tavily 联网搜索
│   │   ├── vector_store.py      # ChromaDB 本地 RAG
│   │   ├── ocr_parser.py        # Mathpix OCR
│   │   ├── geometry_drawer.py   # Matplotlib 几何绘图
│   │   └── pdf_renderer.py      # WeasyPrint HTML→PDF
│   └── tests/                   # 测试
│       ├── test_geometry.py     # 几何绘图测试
│       ├── test_pdf_renderer.py # PDF 渲染测试
│       ├── test_agents.py       # Agent 单元测试
│       └── test_integration.py  # API 集成测试
│
├── frontend/                    # React 前端
│   ├── src/
│   │   ├── App.tsx              # 主布局
│   │   ├── components/
│   │   │   ├── TaskForm.tsx     # 任务创建表单
│   │   │   ├── TaskProgress.tsx # 实时进度展示
│   │   │   └── PDFPreview.tsx   # PDF 在线预览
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
└── product_requirements.md      # 产品需求文档
```

## 🚀 快速开始

### 环境要求

| 依赖 | 版本 | 说明 |
|---|---|---|
| Python | 3.11+ | 后端运行环境 |
| Node.js | 18+ | 前端构建 |
| npm / pnpm | - | 前端包管理 |

### 1. 配置 API Keys

```bash
cd backend
cp .env.example .env
```

编辑 `.env` 文件，填入你的 API Keys：

```env
# 必填 — LLM 推理
ANTHROPIC_API_KEY=sk-ant-xxxxx

# 可选 — OCR 试卷解析（不填则 OCR 功能不可用）
MATHPIX_APP_ID=xxxxx
MATHPIX_APP_KEY=xxxxx

# 可选 — 联网搜索（不填则联网搜索不可用，可用本地题库替代）
TAVILY_API_KEY=tvly-xxxxx
```

> **最低可用配置**：仅填 `ANTHROPIC_API_KEY` 即可使用"本地题库"模式。

### 2. 启动后端

```bash
cd backend

# 创建虚拟环境（推荐）
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 启动服务
python main.py
```

后端默认运行在 `http://localhost:8000`，API 文档访问 `http://localhost:8000/docs`。

### 3. 启动前端

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端默认运行在 `http://localhost:5173`，自动代理 API 请求到后端。

### 4. 使用系统

1. 打开浏览器访问 `http://localhost:5173`
2. 选择数据获取方式（联网搜索 / 本地题库 / 上传试卷）
3. 填写年级、知识点、难度、题目数量
4. （可选）上传排版参考 PDF 模板
5. 点击"开始生成教案"
6. 实时查看 6 个 Agent 的执行进度
7. 完成后在线预览或下载 PDF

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

## 🔧 技术栈

| 层级 | 技术 |
|---|---|
| 前端 | React 19 + TypeScript + Vite + Ant Design 5 |
| 后端框架 | Python FastAPI（async + SSE） |
| Multi-Agent | LangGraph（有向图状态机） |
| LLM | Claude API（Anthropic） |
| OCR | Mathpix API |
| 联网搜索 | Tavily Search API |
| 本地 RAG | ChromaDB + sentence-transformers |
| 几何绘图 | Matplotlib + Shapely + SymPy |
| PDF 生成 | WeasyPrint（HTML+CSS → PDF） |
| 模板引擎 | Jinja2 |
| 数据库 | SQLite（元数据）+ ChromaDB（向量） |

## 📡 API 接口速查

| Method | Endpoint | 说明 |
|---|---|---|
| `POST` | `/api/v1/tasks` | 创建生成任务 |
| `GET` | `/api/v1/tasks/{id}` | 查询任务状态 |
| `DELETE` | `/api/v1/tasks/{id}` | 取消任务 |
| `GET` | `/api/v1/tasks/{id}/stream` | SSE 实时进度 |
| `GET` | `/api/v1/tasks/{id}/preview` | PDF 在线预览 |
| `GET` | `/api/v1/tasks/{id}/download` | 下载 PDF |
| `POST` | `/api/v1/upload/paper` | 上传试卷 |
| `POST` | `/api/v1/upload/template` | 上传风格模板 |
| `POST` | `/api/v1/upload/local-db` | 导入本地题库 |

## ⚠️ 已知限制

1. **WeasyPrint 字体**：Linux 服务器需手动安装中文字体（`fonts-wqy-zenhei`）
2. **Mathpix 配额**：免费版有每月调用次数限制
3. **本地存储**：任务数据存储在内存中，重启后丢失（生产环境应换 SQLite）
4. **并发限制**：初期为单任务串行执行（可通过 asyncio 扩展）

## 📄 License

MIT
