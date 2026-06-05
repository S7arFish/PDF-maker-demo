"""
QA Engineer — Agent 节点单元测试
覆盖：Orchestrator 路由、数据模型序列化、错误处理、Fallback 机制
"""

import os
import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
import pytest_asyncio

from models.state import AgentState, Question, FigureSpec, StyleTemplate


class TestDataModels:
    """数据模型测试"""

    def test_question_creation(self):
        """Question 模型创建"""
        q = Question(
            id="q_001",
            topic="全等三角形",
            stem="已知 $AB = CD$...",
            difficulty="medium",
        )
        assert q.id == "q_001"
        assert q.has_figure is False
        assert q.has_auxiliary_lines is False

    def test_question_serialization(self):
        """Question 模型序列化"""
        q = Question(id="q_001", topic="test", stem="题干")
        data = q.model_dump()
        assert isinstance(data, dict)
        assert data["id"] == "q_001"

        # 反序列化
        q2 = Question(**data)
        assert q2.id == q.id

    def test_figure_spec_creation(self):
        """FigureSpec 模型创建"""
        spec = FigureSpec(
            type="triangle",
            points=[{"name": "A", "x": 0, "y": 0}],
        )
        assert spec.type == "triangle"
        assert len(spec.points) == 1
        assert len(spec.auxiliary_lines) == 0

    def test_style_template_defaults(self):
        """StyleTemplate 默认值"""
        style = StyleTemplate()
        assert style.page_size == "A4"
        assert style.line_height == 1.6
        assert style.font_family == "SimSun"

    def test_agent_state_creation(self):
        """AgentState 创建"""
        state = AgentState(task_id="test_001", user_input={"topic": "test"})
        assert state.task_id == "test_001"
        assert state.status == "pending"
        assert state.progress == 0.0

    def test_agent_state_to_dict(self):
        """AgentState 可转为 dict（LangGraph 兼容）"""
        state = AgentState(task_id="test_001")
        data = state.model_dump()
        assert isinstance(data, dict)
        assert data["task_id"] == "test_001"


class TestOrchestratorRouting:
    """Orchestrator 路由逻辑测试"""

    @pytest.mark.asyncio
    async def test_web_search_routing(self):
        """web_search 模式应路由到 web"""
        from agents.orchestrator import orchestrator_node

        state = {
            "task_id": "test_001",
            "user_input": {
                "mode": "web_search",
                "grade": "初二",
                "topic": "全等三角形",
            },
            "errors": [],
            "progress": 0,
            "status": "pending",
        }
        # Mock LLM 调用（会失败但不影响路由）
        result = await orchestrator_node(state)

        assert result.get("data_source") == "web"
        assert result.get("current_agent") == "orchestrator"

    @pytest.mark.asyncio
    async def test_local_db_routing(self):
        """local_db 模式应路由到 local_db"""
        from agents.orchestrator import orchestrator_node

        state = {
            "task_id": "test_002",
            "user_input": {
                "mode": "local_db",
                "grade": "初二",
                "topic": "勾股定理",
            },
            "errors": [],
            "progress": 0,
            "status": "pending",
        }
        result = await orchestrator_node(state)
        assert result.get("data_source") == "local_db"

    @pytest.mark.asyncio
    async def test_ocr_routing(self):
        """ocr_upload 模式应路由到 ocr"""
        from agents.orchestrator import orchestrator_node

        state = {
            "task_id": "test_003",
            "user_input": {
                "mode": "ocr_upload",
                "grade": "初二",
                "topic": "一次函数",
            },
            "paper_file_path": "/some/path.pdf",
            "errors": [],
            "progress": 0,
            "status": "pending",
        }
        result = await orchestrator_node(state)
        assert result.get("data_source") == "ocr"

    @pytest.mark.asyncio
    async def test_missing_topic_fails(self):
        """缺少 topic 应标记失败"""
        from agents.orchestrator import orchestrator_node

        state = {
            "task_id": "test_004",
            "user_input": {"mode": "web_search", "grade": "初二"},
            "errors": [],
            "progress": 0,
            "status": "pending",
        }
        result = await orchestrator_node(state)
        assert result.get("status") == "failed"
        assert any("topic" in e for e in result.get("errors", []))


class TestFallbackMechanisms:
    """Fallback 机制测试"""

    @pytest.mark.asyncio
    async def test_retrieval_no_results(self):
        """检索无结果时不崩溃"""
        from agents.retrieval import retrieval_node

        state = {
            "user_input": {"topic": "不存在的知识点xyz", "grade": "初三", "difficulty": "hard", "question_count": 5},
            "data_source": "web",
            "errors": [],
        }
        # Tavily key 未配置时应 graceful 处理
        result = await retrieval_node(state)
        assert "raw_questions" in result
        assert isinstance(result["raw_questions"], list)

    @pytest.mark.asyncio
    async def test_ocr_no_file(self):
        """无文件路径时 OCR 应返回错误"""
        from agents.ocr import ocr_node

        state = {
            "user_input": {"grade": "初二"},
            "paper_file_path": None,
            "errors": [],
        }
        result = await ocr_node(state)
        assert "error" in str(result.get("errors", []))

    @pytest.mark.asyncio
    async def test_pedagogy_empty_input(self):
        """空题目列表时 Pedagogy 应优雅处理"""
        from agents.pedagogy import pedagogy_node

        state = {
            "raw_questions": [],
            "user_input": {},
            "data_source": "web",
            "errors": [],
        }
        result = await pedagogy_node(state)
        assert result.get("questions") == []

    @pytest.mark.asyncio
    async def test_geometry_no_questions(self):
        """无题目时 Geometry 应跳过"""
        from agents.geometry import geometry_node

        state = {"questions": [], "errors": []}
        result = await geometry_node(state)
        assert "无需处理" in result.get("message", "")


class TestGraphCompilation:
    """LangGraph 图编译测试"""

    def test_graph_builds(self):
        """图应能成功编译"""
        from graph import build_graph

        graph = build_graph()
        app = graph.compile()
        assert app is not None

    def test_graph_singleton(self):
        """单例模式"""
        from graph import get_graph_app

        app1 = get_graph_app()
        app2 = get_graph_app()
        assert app1 is app2
