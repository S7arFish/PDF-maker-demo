"""
📖 Pedagogy Agent — 教研编排
负责将原始题目按知识点分类，生成详细解析，标记几何题和辅助线需求
"""

import asyncio
import json
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from llm_factory import create_llm, ainvoke_with_retry

from models.state import AgentState, Question, FigureSpec
from config import settings
from prompts.pedagogy_prompt import PEDAGOGY_SYSTEM_PROMPT, PEDAGOGY_USER_PROMPT


async def pedagogy_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Pedagogy 节点：分类整理 + 生成解析

    输入: AgentState（raw_questions）
    输出: 更新后的 AgentState（questions, progress）
    """
    raw_questions = state.get("raw_questions", [])
    user_input = state.get("user_input", {})

    updates = {
        "current_agent": "pedagogy",
        "progress": 40.0,
        "message": "正在进行教研编排...",
    }

    if not raw_questions:
        updates["errors"] = state.get("errors", []) + ["没有待处理的题目数据"]
        updates["questions"] = []
        return updates

    try:
        llm = create_llm(temperature=0.4, max_tokens=8192)

        user_prompt = PEDAGOGY_USER_PROMPT.format(
            questions_json=json.dumps(raw_questions, ensure_ascii=False, indent=2)
        )

        updates["message"] = f"正在为 {len(raw_questions)} 道题目生成解析和分类..."
        updates["progress"] = 50.0

        # 慢速 provider（如 mimo/ollama）为多道真题生成详细解析可能较慢，
        # 给足超时；空内容会自动重试；即便最终超时也会走下方 fallback 降级出 PDF，不会卡死。
        response = await ainvoke_with_retry(
            llm,
            [
                SystemMessage(content=PEDAGOGY_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ],
            timeout=300,
            retries=2,  # 教研单次很贵，只对“空内容/异常”重试一次，超时则直接降级
        )

        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        parsed = json.loads(content.strip())
        categories = parsed.get("categories", [])

        # 将分类结果扁平化为 Question 列表
        questions = []
        q_counter = 0
        for category in categories:
            topic = category.get("topic", "未分类")
            for sub in category.get("sub_topics", []):
                for q in sub.get("questions", []):
                    q_counter += 1
                    question = Question(
                        id=q.get("id", f"q_{q_counter:03d}"),
                        source=state.get("data_source", "web"),
                        topic=topic,
                        sub_topic=sub.get("name", ""),
                        stem=q.get("stem", ""),
                        has_figure=q.get("has_figure", False),
                        has_auxiliary_lines=q.get("has_auxiliary_lines", False),
                        solution=q.get("solution", ""),
                        answer=q.get("answer", ""),
                        difficulty=q.get("difficulty", "medium"),
                        method_tags=q.get("method_tags", []),
                        source_paper=q.get("source", ""),
                    )
                    questions.append(question)

        # 保存分类结构（用于后续排版）
        updates["questions"] = [q.model_dump() for q in questions]
        updates["raw_questions"] = categories  # 保留分类结构供排版使用
        updates["progress"] = 60.0
        updates["message"] = f"教研编排完成：{len(questions)} 道题，{len(categories)} 个知识点"

    except json.JSONDecodeError:
        updates["errors"] = state.get("errors", []) + ["教研编排 JSON 解析失败，LLM 输出格式异常（已降级为基础排版）"]
        _apply_fallback(updates, raw_questions, state)
    except asyncio.TimeoutError:
        updates["errors"] = state.get("errors", []) + ["教研编排超时（LLM 响应过慢，已降级为基础排版，建议改用更快的模型）"]
        _apply_fallback(updates, raw_questions, state)
    except Exception as e:
        updates["errors"] = state.get("errors", []) + [f"教研编排失败: {str(e) or type(e).__name__}（已降级为基础排版）"]
        _apply_fallback(updates, raw_questions, state)

    return updates


def _apply_fallback(updates: dict, raw_questions: list[dict], state: dict) -> None:
    """
    教研 LLM 失败时的降级：直接用检索到的原始题目构建可排版的 questions，
    保证流程仍能产出 PDF（仅缺少 AI 生成的详细解析）。
    """
    questions = []
    for i, rq in enumerate(raw_questions, 1):
        q = Question(
            id=rq.get("id", f"q_{i:03d}"),
            source=state.get("data_source", "web"),
            topic=rq.get("topic", "未分类"),
            sub_topic=rq.get("sub_topic", ""),
            stem=rq.get("stem", ""),
            has_figure=rq.get("has_figure", False),
            has_auxiliary_lines=rq.get("has_auxiliary_lines", False),
            solution=rq.get("solution", "（本题解析未能自动生成，请改用更快/更稳定的模型重试）"),
            answer=rq.get("answer", ""),
            difficulty=rq.get("difficulty", "medium"),
            method_tags=rq.get("method_tags", []),
            source_paper=rq.get("source", ""),
        )
        questions.append(q)
    updates["questions"] = [q.model_dump() for q in questions]
    updates["progress"] = 60.0
    updates["message"] = f"教研编排降级完成：{len(questions)} 道题（基础排版，无详细解析）"
