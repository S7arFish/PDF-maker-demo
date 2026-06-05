"""
SSE 流式推送 API 路由
实时推送任务进度到前端
"""

import asyncio
import json
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from api.tasks import _tasks

router = APIRouter(prefix="/api/v1/tasks", tags=["stream"])


async def _event_generator(task_id: str) -> AsyncGenerator[str, None]:
    """SSE 事件生成器"""
    task = _tasks.get(task_id)
    if not task:
        yield f"event: error\ndata: {json.dumps({'error': '任务不存在'})}\n\n"
        return

    last_progress = -1.0
    last_message = ""

    while True:
        current_status = task.get("status", "pending")
        current_progress = task.get("progress", 0)
        current_message = task.get("message", "")

        # 仅在状态变化时推送
        if current_progress != last_progress or current_message != last_message:
            event_data = {
                "task_id": task_id,
                "agent": task.get("state", {}).get("current_agent", ""),
                "progress": current_progress,
                "message": current_message,
                "status": current_status,
            }
            yield f"event: progress\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"
            last_progress = current_progress
            last_message = current_message

        # 任务完成或失败时发送终止事件
        if current_status in ("completed", "failed"):
            final_data = {
                "task_id": task_id,
                "status": current_status,
                "progress": current_progress,
                "message": current_message,
                "pdf_url": f"/api/v1/tasks/{task_id}/download" if current_status == "completed" else None,
                "errors": task.get("errors", []),
            }
            yield f"event: complete\ndata: {json.dumps(final_data, ensure_ascii=False)}\n\n"
            return

        await asyncio.sleep(1)  # 每秒轮询


@router.get("/{task_id}/stream")
async def task_stream(task_id: str):
    """SSE 实时推送任务进度"""
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    return StreamingResponse(
        _event_generator(task_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{task_id}/preview")
async def task_preview(task_id: str):
    """PDF 在线预览"""
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    pdf_path = task.get("output_pdf_path")
    if not pdf_path:
        raise HTTPException(status_code=404, detail="PDF 尚未生成")

    import os
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF 文件不存在")

    from fastapi.responses import FileResponse
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.get("/{task_id}/download")
async def task_download(task_id: str):
    """下载生成的 PDF"""
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    pdf_path = task.get("output_pdf_path")
    if not pdf_path:
        raise HTTPException(status_code=404, detail="PDF 尚未生成")

    import os
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF 文件不存在")

    from fastapi.responses import FileResponse
    filename = os.path.basename(pdf_path)
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
