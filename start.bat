@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM AI 初中数学教案生成系统 — Windows 一键启动脚本

echo.
echo ╔══════════════════════════════════════════╗
echo ║   AI 初中数学教案生成系统 — 一键启动     ║
echo ╚══════════════════════════════════════════╝
echo.

set "SCRIPT_DIR=%~dp0"
set "BACKEND_DIR=%SCRIPT_DIR%backend"
set "FRONTEND_DIR=%SCRIPT_DIR%frontend"
set "ENV_FILE=%BACKEND_DIR%\.env"
set "VENV_DIR=%BACKEND_DIR%\.venv"

REM ===== 检查 Python =====
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Python！请先安装 Python 3.11+
    echo   下载地址: https://www.python.org/downloads/
    echo   安装时请勾选 "Add Python to PATH"
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set "PY_VER=%%v"
echo [OK]   Python %PY_VER%

REM ===== 检查 Node.js =====
where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Node.js！请先安装 Node.js 18+
    echo   下载地址: https://nodejs.org/
    pause
    exit /b 1
)

for /f %%v in ('node --version 2^>^&1') do set "NODE_VER=%%v"
echo [OK]   Node.js %NODE_VER%

where npm >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 npm！通常随 Node.js 一起安装
    pause
    exit /b 1
)

for /f %%v in ('npm --version 2^>^&1') do set "NPM_VER=%%v"
echo [OK]   npm %NPM_VER%

REM ===== .env 配置 =====
if exist "%ENV_FILE%" (
    echo [OK]   .env 配置文件已存在
    goto :install_deps
)

echo.
echo ══ 首次运行，请配置 AI 模型 ══
echo.
echo 请选择 AI 模型提供商：
echo.
echo   1) Anthropic (Claude^)   — 推荐，效果最好
echo   2) OpenAI (GPT^)         — GPT-4o 等
echo   3) DeepSeek             — 国产，性价比高
echo   4) Ollama (本地模型^)     — 免费，需要本地安装 Ollama
echo   5) Google (Gemini^)      — Google 大模型
echo   6) 小米 (MiMo^)          — 小米大模型
echo.

set /p "PROVIDER_CHOICE=请输入编号 (1-6，默认 1): "
if "!PROVIDER_CHOICE!"=="" set "PROVIDER_CHOICE=1"

set "PROVIDER="
set "PROVIDER_NAME="
set "DEFAULT_MODEL="
set "API_KEY="

if "!PROVIDER_CHOICE!"=="1" ( set "PROVIDER=anthropic" & set "PROVIDER_NAME=Anthropic (Claude^)" & set "DEFAULT_MODEL=claude-sonnet-4-20250514" )
if "!PROVIDER_CHOICE!"=="2" ( set "PROVIDER=openai"    & set "PROVIDER_NAME=OpenAI (GPT^)"        & set "DEFAULT_MODEL=gpt-4o" )
if "!PROVIDER_CHOICE!"=="3" ( set "PROVIDER=deepseek"  & set "PROVIDER_NAME=DeepSeek"             & set "DEFAULT_MODEL=deepseek-chat" )
if "!PROVIDER_CHOICE!"=="4" ( set "PROVIDER=ollama"    & set "PROVIDER_NAME=Ollama (本地^)"         & set "DEFAULT_MODEL=qwen2.5:14b" )
if "!PROVIDER_CHOICE!"=="5" ( set "PROVIDER=google"    & set "PROVIDER_NAME=Google (Gemini^)"      & set "DEFAULT_MODEL=gemini-2.0-flash" )
if "!PROVIDER_CHOICE!"=="6" ( set "PROVIDER=mimo"      & set "PROVIDER_NAME=小米 (MiMo^)"           & set "DEFAULT_MODEL=mimo-v2-pro" )

if "!PROVIDER!"=="" (
    echo [ERROR] 请输入 1-6 之间的数字
    pause
    exit /b 1
)

echo [OK]   已选择: !PROVIDER_NAME!
echo.

if "!PROVIDER!"=="anthropic" (
    set /p "API_KEY=请输入 Anthropic API Key (sk-ant-...): "
    if "!API_KEY!"=="" ( echo [ERROR] API Key 不能为空！ & pause & exit /b 1 )
)
if "!PROVIDER!"=="openai" (
    set /p "API_KEY=请输入 OpenAI API Key (sk-proj-...): "
    if "!API_KEY!"=="" ( echo [ERROR] API Key 不能为空！ & pause & exit /b 1 )
)
if "!PROVIDER!"=="deepseek" (
    set /p "API_KEY=请输入 DeepSeek API Key (sk-...): "
    if "!API_KEY!"=="" ( echo [ERROR] API Key 不能为空！ & pause & exit /b 1 )
)
if "!PROVIDER!"=="ollama" (
    echo Ollama 无需 API Key，请确保已安装 Ollama 并下载了模型
    echo 安装: https://ollama.com/
    echo 下载模型: ollama pull qwen2.5:14b
)
if "!PROVIDER!"=="google" (
    set /p "API_KEY=请输入 Google API Key (AIza...): "
    if "!API_KEY!"=="" ( echo [ERROR] API Key 不能为空！ & pause & exit /b 1 )
)
if "!PROVIDER!"=="mimo" (
    set /p "API_KEY=请输入小米 MiMo API Key: "
    if "!API_KEY!"=="" ( echo [ERROR] API Key 不能为空！ & pause & exit /b 1 )
)

echo.
echo Tavily API Key 用于联网搜索真题（可选，不填则只能用本地题库）
echo 获取地址: https://tavily.com/
set /p "TAVILY_KEY=请输入 Tavily API Key (直接回车跳过): "

echo.
echo Mathpix 用于 OCR 识别试卷图片（可选）
echo 获取地址: https://mathpix.com/
set /p "MATHPIX_ID=请输入 Mathpix App ID (直接回车跳过): "
if not "!MATHPIX_ID!"=="" (
    set /p "MATHPIX_KEY=请输入 Mathpix App Key: "
)

REM 写入 .env
(
echo # AI 初中数学教案生成系统 — 配置文件
echo # 此文件由启动脚本自动生成，也可以在前端"设置"页面修改
echo.
echo # === AI 模型提供商 ===
echo LLM_PROVIDER=!PROVIDER!
echo LLM_MODEL=!DEFAULT_MODEL!
echo.
echo # === 各厂商 API Key ===
echo ANTHROPIC_API_KEY=
echo OPENAI_API_KEY=
echo DEEPSEEK_API_KEY=
echo GOOGLE_API_KEY=
echo MIMO_API_KEY=
echo TAVILY_API_KEY=!TAVILY_KEY!
echo MATHPIX_APP_ID=!MATHPIX_ID!
echo MATHPIX_APP_KEY=!MATHPIX_KEY!
) > "%ENV_FILE%"

echo.
echo [OK]   配置已保存到 backend\.env

REM ===== 安装依赖 =====
:install_deps

echo.
echo [INFO] 检查后端依赖...

if not exist "%VENV_DIR%" (
    echo [INFO] 创建 Python 虚拟环境...
    python -m venv "%VENV_DIR%"
    echo [OK]   虚拟环境已创建
)

call "%VENV_DIR%\Scripts\activate.bat"

python -c "import uvicorn" >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] 安装后端依赖（首次安装可能需要几分钟）...
    pip install -r "%BACKEND_DIR%\requirements.txt" -q
    echo [OK]   后端依赖安装完成
) else (
    echo [OK]   后端依赖已就绪
)

echo.
echo [INFO] 检查前端依赖...

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [INFO] 安装前端依赖（首次安装可能需要几分钟）...
    cd /d "%FRONTEND_DIR%"
    npm install --silent
    echo [OK]   前端依赖安装完成
) else (
    echo [OK]   前端依赖已就绪
)

REM ===== 启动服务 =====

echo.
echo [INFO] 启动后端服务 (端口 8000)...
cd /d "%BACKEND_DIR%"
call "%VENV_DIR%\Scripts\activate.bat"
start "后端服务" python main.py

echo [INFO] 启动前端服务 (端口 5173)...
cd /d "%FRONTEND_DIR%"
start "前端服务" npm run dev

echo.
echo [INFO] 等待服务启动...
timeout /t 5 /nobreak >nul

REM 打开浏览器
start http://localhost:5173

echo.
echo ╔══════════════════════════════════════════╗
echo ║           ✅ 系统已启动！                 ║
echo ║                                          ║
echo ║   前端: http://localhost:5173             ║
echo ║   后端: http://localhost:8000             ║
echo ║   API 文档: http://localhost:8000/docs    ║
echo ║                                          ║
echo ║   关闭此窗口不会停止服务                   ║
echo ║   请分别关闭 "后端服务" 和 "前端服务" 窗口  ║
echo ╚══════════════════════════════════════════╝
echo.

pause
