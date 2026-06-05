"""
📐 Geometry Agent — 几何图形与辅助线处理
负责识别需要配图的题目，调用绘图引擎生成几何图形（含辅助线）
"""

import json
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

from models.state import AgentState, Question, FigureSpec
from config import settings
from tools.geometry_drawer import geometry_draw_tool
from prompts.geometry_prompt import GEOMETRY_SYSTEM_PROMPT, GEOMETRY_USER_PROMPT


async def geometry_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Geometry 节点：为需要配图的题目生成几何图形

    输入: AgentState（questions）
    输出: 更新后的 AgentState（questions 含 figure_path/aux_figure_path, progress）
    """
    questions = state.get("questions", [])

    updates = {
        "current_agent": "geometry",
        "progress": 65.0,
        "message": "正在处理几何图形...",
    }

    if not questions:
        updates["message"] = "无需处理几何图形"
        updates["progress"] = 80.0
        return updates

    # 筛选需要配图的题目
    geo_questions = [q for q in questions if q.get("has_figure")]
    if not geo_questions:
        updates["message"] = "当前题目无需几何配图"
        updates["progress"] = 80.0
        return updates

    updates["message"] = f"发现 {len(geo_questions)} 道需要配图的题目，正在生成图形..."

    try:
        llm = ChatAnthropic(
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            temperature=0.2,
            max_tokens=2048,
        )
    except Exception as e:
        updates["errors"] = state.get("errors", []) + [f"LLM 初始化失败: {str(e)}"]
        updates["progress"] = 80.0
        return updates

    processed = []
    for i, q in enumerate(questions):
        if not q.get("has_figure"):
            processed.append(q)
            continue

        updates["message"] = f"正在绘制第 {i+1}/{len(questions)} 题的几何图形..."
        updates["progress"] = 65.0 + (15.0 * (i + 1) / len(questions))

        try:
            # 用 LLM 生成绘图参数
            user_prompt = GEOMETRY_USER_PROMPT.format(
                stem=q.get("stem", ""),
                solution=q.get("solution", ""),
            )

            response = await llm.ainvoke([
                SystemMessage(content=GEOMETRY_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ])

            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            figure_spec = json.loads(content.strip())

            # 绘制基础图形
            result = geometry_draw_tool(
                figure_spec=figure_spec,
                show_auxiliary=False,
            )
            if "error" not in result:
                q["figure_path"] = result["path"]

            # 如果需要辅助线，绘制带辅助线的版本
            if q.get("has_auxiliary_lines") and figure_spec.get("auxiliary_lines"):
                aux_result = geometry_draw_tool(
                    figure_spec=figure_spec,
                    show_auxiliary=True,
                )
                if "error" not in aux_result:
                    q["aux_figure_path"] = aux_result["path"]

        except json.JSONDecodeError:
            updates["errors"] = state.get("errors", []) + [
                f"题目 {q.get('id', i)} 几何参数 JSON 解析失败"
            ]
        except Exception as e:
            updates["errors"] = state.get("errors", []) + [
                f"题目 {q.get('id', i)} 图形绘制失败: {str(e)}"
            ]

        processed.append(q)

    updates["questions"] = processed
    updates["progress"] = 80.0
    updates["message"] = "几何图形处理完成"

    return updates
