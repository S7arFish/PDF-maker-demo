"""
📚 Retrieval Agent — 题库检索
负责联网搜索或本地 RAG 检索，获取原始题目数据
"""

import asyncio
import json
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from llm_factory import create_llm, ainvoke_with_retry

from models.state import AgentState
from config import settings
from tools.web_search import web_search_tool, format_search_results
from tools.vector_store import vector_store_tool
from prompts.retrieval_prompt import RETRIEVAL_SYSTEM_PROMPT, RETRIEVAL_USER_PROMPT


async def retrieval_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Retrieval 节点：根据数据源获取题目

    输入: AgentState
    输出: 更新后的 AgentState（raw_questions, progress）
    """
    user_input = state.get("user_input", {})
    data_source = state.get("data_source", "web")
    topic = user_input.get("topic", "")
    grade = user_input.get("grade", "初二")
    difficulty = user_input.get("difficulty", "medium")
    count = user_input.get("question_count", 10)

    updates = {
        "current_agent": "retrieval",
        "progress": 15.0,
        "message": "正在检索题目...",
    }

    raw_results = []

    if data_source == "web":
        # === 联网搜索 ===
        keywords = user_input.get("search_keywords", [f"{grade} {topic} 中考真题"])
        all_search_results = []

        for kw in keywords[:3]:  # 最多搜 3 组关键词
            results = web_search_tool(kw, max_results=5)
            all_search_results.extend(results)

        updates["message"] = f"搜索完成，获取到 {len(all_search_results)} 条结果，正在筛选..."

        # 用 LLM 从搜索结果中提取结构化题目
        try:
            llm = create_llm(temperature=0.3, max_tokens=4096)

            search_text = format_search_results(all_search_results)
            user_prompt = RETRIEVAL_USER_PROMPT.format(
                grade=grade,
                topic=topic,
                difficulty=difficulty,
                count=count,
                source_type="联网搜索结果",
                source_content=search_text,
            )

            response = await ainvoke_with_retry(
                llm,
                [
                    SystemMessage(content=RETRIEVAL_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ],
                timeout=150,
                retries=3,  # mimo 偶发返回空内容，自动重试
            )

            # 解析 LLM 输出的 JSON
            content = response.content
            # 提取 JSON 部分（兼容 markdown code block）
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            raw_results = json.loads(content.strip())
            if isinstance(raw_results, dict):
                raw_results = raw_results.get("questions", [raw_results])

        except json.JSONDecodeError:
            updates["errors"] = state.get("errors", []) + ["搜索结果 JSON 解析失败"]
            raw_results = []
        except Exception as e:
            updates["errors"] = state.get("errors", []) + [f"题目提取失败: {str(e)}"]
            raw_results = []

    elif data_source == "local_db":
        # === 本地 RAG 检索 ===
        query = f"{grade} {topic} {difficulty}"
        vector_results = vector_store_tool(
            query=query,
            n_results=count,
            topic_filter=topic if topic else None,
        )

        if vector_results and "error" not in vector_results[0]:
            for item in vector_results:
                meta = item.get("metadata", {})
                raw_results.append({
                    "stem": meta.get("stem", item.get("content", "")),
                    "source": meta.get("source", "本地题库"),
                    "difficulty": meta.get("difficulty", "medium"),
                    "topic": meta.get("topic", topic),
                    "similarity": item.get("similarity", 0),
                })
        else:
            updates["errors"] = state.get("errors", []) + ["本地题库检索无结果或出错"]

    updates["raw_questions"] = raw_results
    updates["progress"] = 30.0
    updates["message"] = f"检索完成，共获取 {len(raw_results)} 道题目"

    return updates
