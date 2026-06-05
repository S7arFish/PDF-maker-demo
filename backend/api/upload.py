"""
文件上传 API 路由
"""

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

from config import settings
from tools.vector_store import add_questions_to_db

router = APIRouter(prefix="/api/v1/upload", tags=["upload"])


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    size_kb: float
    message: str


@router.post("/paper", response_model=UploadResponse)
async def upload_paper(file: UploadFile = File(...)):
    """上传试卷文件（PDF/图片）"""
    allowed_ext = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed_ext:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {suffix}。支持: {', '.join(allowed_ext)}",
        )

    file_id = f"paper_{uuid.uuid4().hex[:12]}{suffix}"
    save_path = os.path.join(settings.upload_dir, file_id)

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return UploadResponse(
        file_id=file_id,
        filename=file.filename or file_id,
        size_kb=round(len(content) / 1024, 2),
        message="试卷上传成功",
    )


@router.post("/template", response_model=UploadResponse)
async def upload_template(file: UploadFile = File(...)):
    """上传风格参考模板 PDF"""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".pdf":
        raise HTTPException(status_code=400, detail="风格模板仅支持 PDF 格式")

    file_id = f"template_{uuid.uuid4().hex[:12]}.pdf"
    save_path = os.path.join(settings.upload_dir, file_id)

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return UploadResponse(
        file_id=file_id,
        filename=file.filename or file_id,
        size_kb=round(len(content) / 1024, 2),
        message="风格模板上传成功",
    )


@router.post("/local-db")
async def upload_to_local_db(file: UploadFile = File(...)):
    """上传题库文件到本地 RAG 向量库"""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".json", ".txt", ".csv"}:
        raise HTTPException(
            status_code=400,
            detail="题库文件支持 JSON/TXT/CSV 格式"
        )

    content = await file.read()
    text = content.decode("utf-8")

    # 简单解析：假设 JSON 格式为题目列表
    import json
    try:
        if suffix == ".json":
            questions = json.loads(text)
            if isinstance(questions, dict):
                questions = questions.get("questions", [questions])
        else:
            # TXT/CSV 按行拆分作为简单题目
            questions = [{"stem": line.strip()} for line in text.split("\n") if line.strip()]
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="JSON 解析失败，请检查格式")

    result = add_questions_to_db(questions, source_name=file.filename or "unknown")

    return {
        "added": result["added"],
        "duplicates": result["duplicates"],
        "message": f"成功导入 {result['added']} 道题，{result['duplicates']} 道重复跳过",
    }
