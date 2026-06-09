"""
📐 Geometry Agent — 几何图形与辅助线处理
负责识别需要配图的题目，调用绘图引擎生成几何图形（含辅助线）
"""

import asyncio
import json
import re
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from llm_factory import create_llm

from models.state import AgentState, Question, FigureSpec
from config import settings
from tools.geometry_drawer import geometry_draw_tool
from prompts.geometry_prompt import GEOMETRY_SYSTEM_PROMPT, GEOMETRY_USER_PROMPT


def _extract_json(text: str) -> dict | None:
    """从 LLM 输出中提取 JSON，支持多种格式和容错"""
    if not text:
        return None

    # 方法1：提取 ```json ... ``` 代码块
    match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 方法2：提取 ``` ... ``` 代码块
    match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 方法3：提取 { ... } 最外层 JSON 对象
    # 找到第一个 { 和最后一个 }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        raw = text[start:end + 1]
        # 清理常见问题
        # 移除尾随逗号（,} 或 ,]）
        raw = re.sub(r',\s*([}\]])', r'\1', raw)
        # 移除单行注释 // ...
        raw = re.sub(r'//[^\n]*', '', raw)
        # 移除多行注释 /* ... */
        raw = re.sub(r'/\*.*?\*/', '', raw, flags=re.DOTALL)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

    # 方法4：尝试修复常见 JSON 错误
    if start != -1 and end != -1:
        raw = text[start:end + 1]
        # 替换单引号为双引号
        raw = raw.replace("'", '"')
        # 修复未加引号的键名
        raw = re.sub(r'(\w+)\s*:', r'"\1":', raw)
        # 移除尾随逗号
        raw = re.sub(r',\s*([}\]])', r'\1', raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

    return None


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
        llm = create_llm(temperature=0.2, max_tokens=2048)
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

            response = await asyncio.wait_for(
                llm.ainvoke([
                    SystemMessage(content=GEOMETRY_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ]),
                timeout=60,  # 60秒超时
            )

            content = response.content
            figure_spec = _extract_json(content)

            if figure_spec is None:
                updates["errors"] = state.get("errors", []) + [
                    f"题目 {q.get('id', i)} 几何参数 JSON 解析失败"
                ]
                processed.append(q)
                continue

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
