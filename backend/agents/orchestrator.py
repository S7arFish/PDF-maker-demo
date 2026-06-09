"""
🎯 Orchestrator Agent — 中控调度
负责解析用户意图、路由到正确的数据源、协调整个流水线
"""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from llm_factory import create_llm, ainvoke_with_retry

from models.state import AgentState
from config import settings


# Orchestrator 的系统提示
ORCHESTRATOR_SYSTEM = """你是数学教案生成系统的中控调度器（Orchestrator）。

你的职责：
1. 解析用户的生成需求（年级、知识点、难度、题目数量）
2. 确定数据获取方式（web_search / local_db / ocr_upload）
3. 返回结构化的任务参数，供下游 Agent 使用

注意：
- 如果用户上传了试卷文件，使用 ocr_upload 方式
- 如果用户指定了本地题库，使用 local_db 方式
- 默认使用 web_search 方式联网搜索真题
- 所有输出必须是合法的 JSON"""


async def orchestrator_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Orchestrator 节点：解析用户输入，确定任务参数

    输入: AgentState
    输出: 更新后的 AgentState（data_source, current_agent, progress）
    """
    task_id = state.get("task_id") or str(uuid.uuid4())[:12]
    user_input = state.get("user_input", {})

    # 更新状态
    updates = {
        "task_id": task_id,
        "current_agent": "orchestrator",
        "status": "running",
        "progress": 5.0,
        "message": "正在分析任务需求...",
    }

    # 简单路由逻辑（无需 LLM 调用，降低延迟）
    mode = user_input.get("mode", "web_search")

    if mode == "ocr_upload" and state.get("paper_file_path"):
        updates["data_source"] = "ocr"
        updates["message"] = "已识别为试卷上传模式，准备 OCR 解析..."
    elif mode == "local_db":
        updates["data_source"] = "local_db"
        updates["message"] = "已识别为本地题库模式，准备向量检索..."
    else:
        updates["data_source"] = "web"
        updates["message"] = "已识别为联网搜索模式，准备检索真题..."

    # 验证必要参数
    if not user_input.get("topic"):
        updates["errors"] = state.get("errors", []) + ["缺少必要参数: topic（知识点）"]
        updates["status"] = "failed"
        updates["message"] = "任务参数不完整"
        return updates

    # 用 LLM 增强关键词（可选步骤）
    try:
        llm = create_llm(temperature=0.3, max_tokens=512)

        enhance_prompt = f"""请根据以下需求，生成 2-3 个优化的搜索关键词，用于联网搜索初中数学真题：
年级：{user_input.get('grade', '初二')}
知识点：{user_input.get('topic', '')}
难度：{user_input.get('difficulty', 'medium')}

只输出 JSON 数组，例如：["初二 全等三角形 中考真题 2024", "全等三角形 SAS 判定 例题"]"""

        response = await ainvoke_with_retry(
            llm,
            [
                SystemMessage(content="你是搜索关键词优化助手。只输出 JSON 数组。"),
                HumanMessage(content=enhance_prompt),
            ],
            timeout=30,
            retries=2,
            retry_on_timeout=False,  # 关键词增强是可选步骤，超时直接跳过用默认关键词，不让用户多等
        )

        keywords = json.loads(response.content)
        updates["user_input"] = {**user_input, "search_keywords": keywords}
        updates["progress"] = 10.0
        updates["message"] = f"任务分析完成，搜索关键词: {', '.join(keywords[:3])}"

    except Exception as e:
        # LLM 调用失败时使用原始关键词，不阻塞流程
        updates["user_input"] = {**user_input, "search_keywords": [
            f"{user_input.get('grade', '初二')} {user_input.get('topic', '')} 中考真题"
        ]}
        updates["progress"] = 10.0
        updates["message"] = "任务分析完成（关键词增强跳过）"
        updates["errors"] = state.get("errors", []) + [f"关键词增强失败: {str(e)}"]

    return updates
