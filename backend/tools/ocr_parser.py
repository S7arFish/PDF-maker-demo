"""
OCR 解析工具 — 基于 Mathpix API
支持 PDF 和图片中的数学公式识别
"""

import base64
import json
from pathlib import Path
from typing import Any

import httpx

from config import settings


MATHPIX_API_URL = "https://api.mathpix.com/v3"


async def ocr_parse_tool(file_path: str) -> dict[str, Any]:
    """
    调用 Mathpix OCR 解析试卷文件

    Args:
        file_path: PDF 或图片文件路径

    Returns:
        {"text": str, "latex": str, "confidence": float, "pages": list}
    """
    if not settings.mathpix_app_id or not settings.mathpix_app_key:
        return {"error": "Mathpix API 凭证未配置"}

    path = Path(file_path)
    if not path.exists():
        return {"error": f"文件不存在: {file_path}"}

    headers = {
        "app_id": settings.mathpix_app_id,
        "app_key": settings.mathpix_app_key,
    }

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            # 判断是 PDF 还是图片
            suffix = path.suffix.lower()

            if suffix == ".pdf":
                # PDF → 先上传，再获取转换结果
                result = await _process_pdf(client, path, headers)
            elif suffix in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
                # 图片直接识别
                result = await _process_image(client, path, headers)
            else:
                return {"error": f"不支持的文件格式: {suffix}"}

            return result

    except httpx.TimeoutException:
        return {"error": "OCR 请求超时，请稍后重试"}
    except Exception as e:
        return {"error": f"OCR 解析失败: {str(e)}"}


async def _process_pdf(
    client: httpx.AsyncClient, path: Path, headers: dict
) -> dict[str, Any]:
    """处理 PDF 文件"""
    # 上传 PDF
    with open(path, "rb") as f:
        pdf_data = f.read()

    upload_headers = {**headers, "Content-Type": "application/pdf"}
    resp = await client.post(
        f"{MATHPIX_API_URL}/pdf",
        headers=upload_headers,
        content=pdf_data,
        params={"options_json": json.dumps({
            "conversion_formats": {"md": True},
            "math_inline_delimiters": ["$", "$"],
            "math_display_delimiters": ["$$", "$$"],
        })},
    )

    if resp.status_code != 200:
        return {"error": f"Mathpix PDF 上传失败: {resp.text}"}

    pdf_id = resp.json().get("pdf_id")
    if not pdf_id:
        return {"error": "未获取到 pdf_id"}

    # 轮询等待处理完成
    import asyncio
    for _ in range(60):  # 最多等 60 秒
        await asyncio.sleep(2)
        status_resp = await client.get(
            f"{MATHPIX_API_URL}/pdf/{pdf_id}",
            headers=headers,
        )
        status_data = status_resp.json()
        if status_data.get("status") == "completed":
            # 获取 Markdown 结果
            md_resp = await client.get(
                f"{MATHPIX_API_URL}/pdf/{pdf_id}.md",
                headers=headers,
            )
            text = md_resp.text
            return {
                "text": text,
                "format": "latex_markdown",
                "confidence": status_data.get("confidence", 0),
                "pages": status_data.get("num_pages", 1),
            }
        elif status_data.get("status") == "error":
            return {"error": f"PDF 处理失败: {status_data}"}

    return {"error": "PDF 处理超时"}


async def _process_image(
    client: httpx.AsyncClient, path: Path, headers: dict
) -> dict[str, Any]:
    """处理图片文件"""
    with open(path, "rb") as f:
        img_data = base64.b64encode(f.read()).decode()

    suffix = path.suffix.lower().lstrip(".")
    mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "bmp": "bmp"}

    payload = {
        "src": f"data:image/{mime_map.get(suffix, 'png')};base64,{img_data}",
        "formats": ["text", "latex_styled"],
        "math_inline_delimiters": ["$", "$"],
        "math_display_delimiters": ["$$", "$$"],
    }

    resp = await client.post(
        f"{MATHPIX_API_URL}/text",
        headers={**headers, "Content-Type": "application/json"},
        json=payload,
    )

    if resp.status_code != 200:
        return {"error": f"Mathpix 图片识别失败: {resp.text}"}

    data = resp.json()
    return {
        "text": data.get("text", ""),
        "latex": data.get("latex_styled", ""),
        "confidence": data.get("confidence", 0),
        "pages": 1,
    }
