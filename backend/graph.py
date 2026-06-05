"""
LangGraph 图编排 — 定义 Multi-Agent 流水线的有向图
状态机：Orchestrator → Retrieval/OCR → Pedagogy → Geometry → Typesetting
"""

from typing import Any, Literal

from langgraph.graph import StateGraph, END

from agents import (
    orchestrator_node,
    retrieval_node,
    ocr_node,
    pedagogy_node,
    geometry_node,
    typesetting_node,
)


# === 状态类型定义 ===
# LangGraph 使用 dict 作为状态，与 AgentState 对应
GraphState = dict[str, Any]


# === 条件路由函数 ===
def route_after_orchestrator(state: GraphState) -> Literal["retrieval", "ocr", "__end__"]:
    """Orchestrator 之后的路由：根据 data_source 选择数据获取方式"""
    if state.get("status") == "failed":
        return "__end__"

    data_source = state.get("data_source", "web")
    if data_source == "ocr":
        return "ocr"
    else:
        return "retrieval"  # web 和 local_db 都走 retrieval


def should_continue_to_pedagogy(state: GraphState) -> Literal["pedagogy", "__end__"]:
    """数据获取后判断是否继续"""
    if state.get("status") == "failed":
        return "__end__"
    raw = state.get("raw_questions", [])
    if not raw:
        # 没有题目数据，标记失败
        state["status"] = "failed"
        state["message"] = "未获取到任何题目数据"
        return "__end__"
    return "pedagogy"


# === 构建 LangGraph ===
def build_graph() -> StateGraph:
    """
    构建 Multi-Agent 有向图

    流程:
    ┌─────────────┐
    │ Orchestrator │
    └──────┬───────┘
           │
    ┌──────┴──────┐
    ▼             ▼
  Retrieval     OCR
    └──────┬──────┘
           ▼
     Pedagogy
           │
           ▼
     Geometry
           │
           ▼
    Typesetting
           │
           ▼
        END
    """
    workflow = StateGraph(GraphState)

    # 添加节点
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("retrieval", retrieval_node)
    workflow.add_node("ocr", ocr_node)
    workflow.add_node("pedagogy", pedagogy_node)
    workflow.add_node("geometry", geometry_node)
    workflow.add_node("typesetting", typesetting_node)

    # 设置入口
    workflow.set_entry_point("orchestrator")

    # Orchestrator → 条件路由
    workflow.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "retrieval": "retrieval",
            "ocr": "ocr",
            "__end__": END,
        },
    )

    # Retrieval/OCR → 条件判断 → Pedagogy
    workflow.add_conditional_edges(
        "retrieval",
        should_continue_to_pedagogy,
        {"pedagogy": "pedagogy", "__end__": END},
    )
    workflow.add_conditional_edges(
        "ocr",
        should_continue_to_pedagogy,
        {"pedagogy": "pedagogy", "__end__": END},
    )

    # Pedagogy → Geometry
    workflow.add_edge("pedagogy", "geometry")

    # Geometry → Typesetting
    workflow.add_edge("geometry", "typesetting")

    # Typesetting → END
    workflow.add_edge("typesetting", END)

    return workflow


# 编译图（全局单例）
_app = None


def get_graph_app():
    """获取编译后的 LangGraph 应用（单例模式）"""
    global _app
    if _app is None:
        graph = build_graph()
        _app = graph.compile()
    return _app
