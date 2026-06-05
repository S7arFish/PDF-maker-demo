"""
📖 Pedagogy Agent — 教研编排
负责将原始题目按知识点分类，生成详细解析，标记几何题和辅助线需求
"""

import json
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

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
        llm = ChatAnthropic(
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            temperature=0.4,
            max_tokens=8192,
        )

        user_prompt = PEDAGOGY_USER_PROMPT.format(
            questions_json=json.dumps(raw_questions, ensure_ascii=False, indent=2)
        )

        updates["message"] = f"正在为 {len(raw_questions)} 道题目生成解析和分类..."
        updates["progress"] = 50.0

        response = await llm.ainvoke([
            SystemMessage(content=PEDAGOGY_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ])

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
        updates["errors"] = state.get("errors", []) + ["教研编排 JSON 解析失败，LLM 输出格式异常"]
        updates["questions"] = []
    except Exception as e:
        updates["errors"] = state.get("errors", []) + [f"教研编排失败: {str(e)}"]
        updates["questions"] = []

    return updates
