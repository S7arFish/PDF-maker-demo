"""
FastAPI 入口 — AI 初中数学教案生成系统
"""

import sys
from pathlib import Path

# 将 backend 目录加入 Python path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from api.tasks import router as tasks_router
from api.upload import router as upload_router
from api.stream import router as stream_router
from api.config import router as config_router


app = FastAPI(
    title="AI 初中数学教案生成系统",
    description="基于 Multi-Agent 的初中数学学案 PDF 自动生成服务",
    version="0.1.0",
)

# CORS — 开发环境允许所有源，生产环境仅允许指定源
_origins = ["*"] if settings.debug else [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=not settings.debug,  # 生产环境才启用 credentials
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(tasks_router)
app.include_router(upload_router)
app.include_router(stream_router)
app.include_router(config_router)


@app.get("/")
async def root():
    return {
        "name": "AI 初中数学教案生成系统",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
