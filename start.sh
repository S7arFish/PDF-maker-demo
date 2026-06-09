#!/usr/bin/env bash
#
# AI 初中数学教案生成系统 — 一键启动脚本
# macOS / Linux 通用
#

set -e

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # 无颜色

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
ENV_FILE="$BACKEND_DIR/.env"
VENV_DIR="$BACKEND_DIR/.venv"

# WeasyPrint 需要的系统库路径（macOS Homebrew）
if [ -d "/opt/homebrew/lib" ]; then
  export DYLD_LIBRARY_PATH="/opt/homebrew/lib:${DYLD_LIBRARY_PATH:-}"
  export GI_TYPELIB_PATH="/opt/homebrew/lib/girepository-1.0:${GI_TYPELIB_PATH:-}"
  export PKG_CONFIG_PATH="/opt/homebrew/lib/pkgconfig:${PKG_CONFIG_PATH:-}"
fi

# ===== 工具函数 =====

info()  { echo -e "${BLUE}[INFO]${NC}  $1"; }
ok()    { echo -e "${GREEN}[OK]${NC}    $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
err()   { echo -e "${RED}[ERROR]${NC} $1"; }

# 检查命令是否存在
check_cmd() {
  command -v "$1" &>/dev/null
}

# 打印横幅
banner() {
  echo ""
  echo -e "${CYAN}╔══════════════════════════════════════════╗${NC}"
  echo -e "${CYAN}║   AI 初中数学教案生成系统 — 一键启动     ║${NC}"
  echo -e "${CYAN}╚══════════════════════════════════════════╝${NC}"
  echo ""
}

# ===== 环境检查 =====

check_prerequisites() {
  local missing=0

  # Python
  if check_cmd python3; then
    PY=python3
  elif check_cmd python; then
    PY=python
  else
    err "未找到 Python！请先安装 Python 3.11+"
    echo "  下载地址: https://www.python.org/downloads/"
    missing=1
  fi

  if [ $missing -eq 0 ]; then
    PY_VERSION=$($PY --version 2>&1 | grep -oE '[0-9]+\.[0-9]+')
    PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
    PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)
    if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 11 ]; }; then
      err "Python 版本过低 ($PY_VERSION)，需要 3.11+"
      missing=1
    else
      ok "Python $PY_VERSION"
    fi
  fi

  # Node.js
  if check_cmd node; then
    NODE_VERSION=$(node --version | grep -oE '[0-9]+\.[0-9]+')
    NODE_MAJOR=$(echo "$NODE_VERSION" | cut -d. -f1)
    if [ "$NODE_MAJOR" -lt 18 ]; then
      err "Node.js 版本过低 (v$NODE_VERSION)，需要 18+"
      echo "  下载地址: https://nodejs.org/"
      missing=1
    else
      ok "Node.js v$(node --version)"
    fi
  else
    err "未找到 Node.js！请先安装 Node.js 18+"
    echo "  下载地址: https://nodejs.org/"
    missing=1
  fi

  # npm
  if ! check_cmd npm; then
    err "未找到 npm！通常随 Node.js 一起安装"
    missing=1
  else
    ok "npm v$(npm --version)"
  fi

  if [ $missing -ne 0 ]; then
    echo ""
    err "请先安装缺失的依赖，然后重新运行此脚本"
    exit 1
  fi
}

# ===== .env 配置 =====

setup_env() {
  if [ -f "$ENV_FILE" ]; then
    ok ".env 配置文件已存在"
    return
  fi

  echo ""
  echo -e "${CYAN}══ 首次运行，请配置 AI 模型 ══${NC}"
  echo ""
  echo "请选择 AI 模型提供商："
  echo ""
  echo "  1) Anthropic (Claude)   — 推荐，效果最好"
  echo "  2) OpenAI (GPT)         — GPT-4o 等"
  echo "  3) DeepSeek             — 国产，性价比高"
  echo "  4) Ollama (本地模型)     — 免费，需要本地安装 Ollama"
  echo "  5) Google (Gemini)      — Google 大模型"
  echo "  6) 小米 (MiMo)          — 小米大模型"
  echo ""

  while true; do
    read -rp "请输入编号 (1-6，默认 1): " PROVIDER_CHOICE
    PROVIDER_CHOICE=${PROVIDER_CHOICE:-1}
    case "$PROVIDER_CHOICE" in
      1) PROVIDER="anthropic"; PROVIDER_NAME="Anthropic (Claude)"; break ;;
      2) PROVIDER="openai";    PROVIDER_NAME="OpenAI (GPT)"; break ;;
      3) PROVIDER="deepseek";  PROVIDER_NAME="DeepSeek"; break ;;
      4) PROVIDER="ollama";    PROVIDER_NAME="Ollama (本地)"; break ;;
      5) PROVIDER="google";    PROVIDER_NAME="Google (Gemini)"; break ;;
      6) PROVIDER="mimo";      PROVIDER_NAME="小米 (MiMo)"; break ;;
      *) warn "请输入 1-6 之间的数字" ;;
    esac
  done

  ok "已选择: $PROVIDER_NAME"
  echo ""

  # 根据 provider 设置默认模型和读取 API Key
  case "$PROVIDER" in
    anthropic)
      DEFAULT_MODEL="claude-sonnet-4-20250514"
      read -rp "请输入 Anthropic API Key (sk-ant-...): " API_KEY
      if [ -z "$API_KEY" ]; then err "Anthropic API Key 不能为空！"; exit 1; fi
      ;;
    openai)
      DEFAULT_MODEL="gpt-4o"
      read -rp "请输入 OpenAI API Key (sk-proj-...): " API_KEY
      if [ -z "$API_KEY" ]; then err "OpenAI API Key 不能为空！"; exit 1; fi
      ;;
    deepseek)
      DEFAULT_MODEL="deepseek-chat"
      read -rp "请输入 DeepSeek API Key (sk-...): " API_KEY
      if [ -z "$API_KEY" ]; then err "DeepSeek API Key 不能为空！"; exit 1; fi
      ;;
    ollama)
      DEFAULT_MODEL="qwen2.5:14b"
      API_KEY=""
      echo "Ollama 无需 API Key，请确保已安装 Ollama 并下载了模型"
      echo "安装: https://ollama.com/"
      echo "下载模型: ollama pull qwen2.5:14b"
      ;;
    google)
      DEFAULT_MODEL="gemini-2.0-flash"
      read -rp "请输入 Google API Key (AIza...): " API_KEY
      if [ -z "$API_KEY" ]; then err "Google API Key 不能为空！"; exit 1; fi
      ;;
    mimo)
      DEFAULT_MODEL="mimo-v2.5-pro"
      read -rp "请输入小米 MiMo API Key: " API_KEY
      if [ -z "$API_KEY" ]; then err "MiMo API Key 不能为空！"; exit 1; fi
      ;;
  esac

  # 可选：Tavily
  echo ""
  echo "Tavily API Key 用于联网搜索真题（可选，不填则只能用本地题库）"
  echo "获取地址: https://tavily.com/"
  read -rp "请输入 Tavily API Key (直接回车跳过): " TAVILY_KEY

  # 可选：Mathpix
  echo ""
  echo "Mathpix 用于 OCR 识别试卷图片（可选，不填则无法使用上传试卷功能）"
  echo "获取地址: https://mathpix.com/"
  read -rp "请输入 Mathpix App ID (直接回车跳过): " MATHPIX_ID
  if [ -n "$MATHPIX_ID" ]; then
    read -rp "请输入 Mathpix App Key: " MATHPIX_KEY
  fi

  # 写入 .env
  cat > "$ENV_FILE" << EOF
# AI 初中数学教案生成系统 — 配置文件
# 此文件由启动脚本自动生成，也可以在前端"设置"页面修改

# === AI 模型提供商 ===
LLM_PROVIDER=$PROVIDER
LLM_MODEL=$DEFAULT_MODEL

# === 各厂商 API Key ===
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
DEEPSEEK_API_KEY=
GOOGLE_API_KEY=
MIMO_API_KEY=
TAVILY_API_KEY=${TAVILY_KEY:-}
MATHPIX_APP_ID=${MATHPIX_ID:-}
MATHPIX_APP_KEY=${MATHPIX_KEY:-}
EOF

  # 写入选中的 provider 对应的 key
  case "$PROVIDER" in
    anthropic) sed -i '' "s/^ANTHROPIC_API_KEY=.*/ANTHROPIC_API_KEY=$API_KEY/" "$ENV_FILE" 2>/dev/null || sed -i "s/^ANTHROPIC_API_KEY=.*/ANTHROPIC_API_KEY=$API_KEY/" "$ENV_FILE" ;;
    openai)    sed -i '' "s/^OPENAI_API_KEY=.*/OPENAI_API_KEY=$API_KEY/" "$ENV_FILE" 2>/dev/null || sed -i "s/^OPENAI_API_KEY=.*/OPENAI_API_KEY=$API_KEY/" "$ENV_FILE" ;;
    deepseek)  sed -i '' "s/^DEEPSEEK_API_KEY=.*/DEEPSEEK_API_KEY=$API_KEY/" "$ENV_FILE" 2>/dev/null || sed -i "s/^DEEPSEEK_API_KEY=.*/DEEPSEEK_API_KEY=$API_KEY/" "$ENV_FILE" ;;
    google)    sed -i '' "s/^GOOGLE_API_KEY=.*/GOOGLE_API_KEY=$API_KEY/" "$ENV_FILE" 2>/dev/null || sed -i "s/^GOOGLE_API_KEY=.*/GOOGLE_API_KEY=$API_KEY/" "$ENV_FILE" ;;
    mimo)      sed -i '' "s/^MIMO_API_KEY=.*/MIMO_API_KEY=$API_KEY/" "$ENV_FILE" 2>/dev/null || sed -i "s/^MIMO_API_KEY=.*/MIMO_API_KEY=$API_KEY/" "$ENV_FILE" ;;
  esac

  echo ""
  ok "配置已保存到 backend/.env"
}

# ===== 安装依赖 =====

install_backend_deps() {
  info "检查后端依赖..."

  # 创建虚拟环境
  if [ ! -d "$VENV_DIR" ]; then
    info "创建 Python 虚拟环境..."
    $PY -m venv "$VENV_DIR"
    ok "虚拟环境已创建"
  fi

  # 激活虚拟环境
  source "$VENV_DIR/bin/activate"

  # 检查是否已安装（看 uvicorn 是否存在）
  if ! python -c "import uvicorn" &>/dev/null; then
    info "安装后端依赖（首次安装可能需要几分钟）..."
    pip install -r "$BACKEND_DIR/requirements.txt" -q
    ok "后端依赖安装完成"
  else
    ok "后端依赖已就绪"
  fi
}

install_frontend_deps() {
  info "检查前端依赖..."

  if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
    info "安装前端依赖（首次安装可能需要几分钟）..."
    (cd "$FRONTEND_DIR" && npm install --silent)
    ok "前端依赖安装完成"
  else
    ok "前端依赖已就绪"
  fi
}

# ===== 启动服务 =====

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  info "正在关闭服务..."
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null
  # 也清理子进程
  jobs -p | xargs -r kill 2>/dev/null
  ok "已关闭，再见！"
  exit 0
}

start_services() {
  trap cleanup SIGINT SIGTERM

  echo ""
  info "启动后端服务 (端口 8000)..."
  (cd "$BACKEND_DIR" && source "$VENV_DIR/bin/activate" && python main.py) &
  BACKEND_PID=$!

  info "启动前端服务 (端口 5173)..."
  (cd "$FRONTEND_DIR" && npm run dev) &
  FRONTEND_PID=$!

  # 等待服务启动
  echo ""
  info "等待服务启动..."
  sleep 3

  # 打开浏览器
  URL="http://localhost:5173"
  if check_cmd open; then
    open "$URL"          # macOS
  elif check_cmd xdg-open; then
    xdg-open "$URL"      # Linux
  fi

  echo ""
  echo -e "${GREEN}╔══════════════════════════════════════════╗${NC}"
  echo -e "${GREEN}║           ✅ 系统已启动！                 ║${NC}"
  echo -e "${GREEN}║                                          ║${NC}"
  echo -e "${GREEN}║   前端: http://localhost:5173             ║${NC}"
  echo -e "${GREEN}║   后端: http://localhost:8000             ║${NC}"
  echo -e "${GREEN}║   API 文档: http://localhost:8000/docs    ║${NC}"
  echo -e "${GREEN}║                                          ║${NC}"
  echo -e "${GREEN}║   按 Ctrl+C 停止所有服务                  ║${NC}"
  echo -e "${GREEN}╚══════════════════════════════════════════╝${NC}"
  echo ""

  # 等待子进程
  wait
}

# ===== 主流程 =====

main() {
  banner
  check_prerequisites
  setup_env
  install_backend_deps
  install_frontend_deps
  start_services
}

main "$@"
