"""
任务管理 API 路由
"""

import uuid
import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from graph import get_graph_app
from config import settings

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])

# 任务内存存储（初期方案，生产可换 SQLite）
_tasks: dict[str, dict[str, Any]] = {}
_task_locks: dict[str, asyncio.Lock] = {}


class CreateTaskRequest(BaseModel):
    mode: str = "web_search"                 # web_search | local_db | ocr_upload
    grade: str = "初二"
    topic: str = ""
    difficulty: str = "medium"
    question_count: int = 10
    paper_file_id: str | None = None
    template_file_ids: list[str] = []
    title: str = ""


class TaskResponse(BaseModel):
    task_id: str
    status: str
    progress: float
    message: str
    created_at: str
    output_pdf_path: str | None = None
    errors: list[str] = []


@router.post("", response_model=TaskResponse)
async def create_task(req: CreateTaskRequest):
    """创建新的教案生成任务"""
    task_id = f"task_{uuid.uuid4().hex[:12]}"

    # 解析文件路径
    paper_path = None
    if req.paper_file_id:
        import os
        candidate = os.path.join(settings.upload_dir, req.paper_file_id)
        if os.path.exists(candidate):
            paper_path = candidate

    template_paths = []
    for fid in req.template_file_ids:
        import os
        candidate = os.path.join(settings.upload_dir, fid)
        if os.path.exists(candidate):
            template_paths.append(candidate)

    # 初始化状态
    initial_state = {
        "task_id": task_id,
        "user_input": req.model_dump(),
        "data_source": "ocr" if req.mode == "ocr_upload" else ("local_db" if req.mode == "local_db" else "web"),
        "paper_file_path": paper_path,
        "template_file_paths": template_paths,
        "raw_questions": [],
        "questions": [],
        "style_template": {},
        "html_content": "",
        "output_pdf_path": "",
        "current_agent": "",
        "errors": [],
        "progress": 0.0,
        "status": "pending",
        "message": "任务已创建",
    }

    _tasks[task_id] = {
        "task_id": task_id,
        "status": "pending",
        "progress": 0.0,
        "message": "任务已创建",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_pdf_path": None,
        "errors": [],
        "state": initial_state,
    }

    # 后台异步执行图
    asyncio.create_task(_run_graph(task_id, initial_state))

    return TaskResponse(**{k: v for k, v in _tasks[task_id].items() if k != "state"})


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """查询任务状态"""
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return TaskResponse(**{k: v for k, v in task.items() if k != "state"})


@router.delete("/{task_id}")
async def cancel_task(task_id: str):
    """取消任务（标记为 failed）"""
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    task["status"] = "failed"
    task["message"] = "任务已取消"
    if "state" in task:
        task["state"]["status"] = "failed"
    return {"task_id": task_id, "status": "cancelled"}


async def _run_graph(task_id: str, initial_state: dict):
    """后台执行 LangGraph 图"""
    app = get_graph_app()
    task = _tasks[task_id]

    try:
        task["status"] = "running"
        initial_state["status"] = "running"

        # 流式执行图，实时更新任务状态
        async for event in app.astream(initial_state, stream_mode="updates"):
            for node_name, node_output in event.items():
                if isinstance(node_output, dict):
                    # 更新任务状态
                    for key in ["progress", "message", "status", "errors", "output_pdf_path"]:
                        if key in node_output:
                            if key == "errors":
                                task["errors"] = list(set(task.get("errors", []) + node_output[key]))
                            else:
                                task[key] = node_output[key]
                    # 更新内部状态
                    initial_state.update(node_output)

        # 最终状态
        final_state = initial_state
        task["progress"] = final_state.get("progress", 100.0)
        task["message"] = final_state.get("message", "完成")
        task["output_pdf_path"] = final_state.get("output_pdf_path")
        task["state"] = final_state

        # 安全兜底：图已执行结束，任务绝不能停留在 running/pending，
        # 否则 SSE 会无限轮询，前端永远卡在“生成中”（典型表现：卡在 82%）。
        status = final_state.get("status", "")
        if status in ("completed", "failed"):
            task["status"] = status
        elif final_state.get("output_pdf_path"):
            task["status"] = "completed"
            task["progress"] = 100.0
        else:
            task["status"] = "failed"
            errors = task.get("errors", [])
            task["message"] = (
                "生成失败：" + "；".join(errors) if errors
                else "生成失败：未产出 PDF（上游未生成有效题目，请检查检索/教研环节及 API Key 配置）"
            )

    except Exception as e:
        task["status"] = "failed"
        task["message"] = f"执行失败: {str(e)}"
        task["errors"] = task.get("errors", []) + [str(e)]


def get_all_tasks() -> dict:
    """获取所有任务（供 SSE 等使用）"""
    return {k: {kk: vv for kk, vv in v.items() if kk != "state"} for k, v in _tasks.items()}
