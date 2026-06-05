"""
🔍 OCR Agent — 试卷解析
负责调用 Mathpix OCR 解析上传的试卷，提取结构化题目
"""

import json
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

from models.state import AgentState
from config import settings
from tools.ocr_parser import ocr_parse_tool
from prompts.ocr_prompt import OCR_SYSTEM_PROMPT, OCR_USER_PROMPT


async def ocr_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    OCR 节点：解析上传的试卷文件

    仅在 data_source == "ocr" 时执行

    输入: AgentState
    输出: 更新后的 AgentState（raw_questions, progress）
    """
    paper_path = state.get("paper_file_path")
    user_input = state.get("user_input", {})
    grade = user_input.get("grade", "初二")

    updates = {
        "current_agent": "ocr",
        "progress": 15.0,
        "message": "正在 OCR 解析试卷...",
    }

    if not paper_path:
        updates["errors"] = state.get("errors", []) + ["未提供试卷文件路径"]
        updates["raw_questions"] = []
        return updates

    # 调用 Mathpix OCR
    ocr_result = await ocr_parse_tool(paper_path)

    if "error" in ocr_result:
        updates["errors"] = state.get("errors", []) + [ocr_result["error"]]
        updates["raw_questions"] = []
        updates["message"] = f"OCR 解析失败: {ocr_result['error']}"
        return updates

    ocr_text = ocr_result.get("text", "")
    updates["message"] = f"OCR 解析完成（置信度: {ocr_result.get('confidence', 'N/A')}），正在结构化..."

    # 用 LLM 结构化拆分题目
    try:
        llm = ChatAnthropic(
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            temperature=0.2,
            max_tokens=4096,
        )

        user_prompt = OCR_USER_PROMPT.format(ocr_text=ocr_text[:8000], grade=grade)

        response = await llm.ainvoke([
            SystemMessage(content=OCR_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ])

        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        raw_results = json.loads(content.strip())
        if isinstance(raw_results, dict):
            raw_results = raw_results.get("questions", [raw_results])

        updates["raw_questions"] = raw_results
        updates["progress"] = 30.0
        updates["message"] = f"试卷解析完成，共提取 {len(raw_results)} 道题目"

    except json.JSONDecodeError:
        updates["errors"] = state.get("errors", []) + ["OCR 结果 JSON 解析失败"]
        updates["raw_questions"] = []
    except Exception as e:
        updates["errors"] = state.get("errors", []) + [f"结构化处理失败: {str(e)}"]
        updates["raw_questions"] = []

    return updates
