"""
测试通用 fixtures
"""

import sys
from pathlib import Path

# 将 backend 目录加入 path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture
def sample_triangle_spec() -> dict:
    """标准三角形图形规格"""
    return {
        "type": "triangle",
        "points": [
            {"name": "A", "x": 0, "y": 0},
            {"name": "B", "x": 6, "y": 0},
            {"name": "C", "x": 3, "y": 4},
        ],
        "edges": [
            {"from": "A", "to": "B", "style": "solid"},
            {"from": "B", "to": "C", "style": "solid"},
            {"from": "A", "to": "C", "style": "solid"},
        ],
        "angles": [
            {"point": "A", "arms": ["B", "C"], "value": 53, "show": True},
            {"point": "B", "arms": ["A", "C"], "value": 53, "show": True},
        ],
        "auxiliary_lines": [],
        "labels": [],
        "annotations": [],
        "equal_sides": [{"from": "A", "to": "C", "count": 1}, {"from": "B", "to": "C", "count": 1}],
        "right_angles": [],
    }


@pytest.fixture
def sample_triangle_with_aux_spec() -> dict:
    """带辅助线的三角形图形规格"""
    return {
        "type": "triangle",
        "points": [
            {"name": "A", "x": 0, "y": 0},
            {"name": "B", "x": 6, "y": 0},
            {"name": "C", "x": 3, "y": 4},
            {"name": "D", "x": 3, "y": 0},  # 辅助点：AB 中点
            {"name": "E", "x": 4.5, "y": 2},  # 辅助点
        ],
        "edges": [
            {"from": "A", "to": "B", "style": "solid"},
            {"from": "B", "to": "C", "style": "solid"},
            {"from": "A", "to": "C", "style": "solid"},
        ],
        "angles": [],
        "auxiliary_lines": [
            {"from": "C", "to": "D", "style": "dashed", "color": "#e74c3c", "description": "中线 CD"},
            {"from": "A", "to": "E", "style": "dashed", "color": "#3498db", "description": "辅助线 AE", "arrow": True},
        ],
        "labels": [
            {"text": "AB = 6", "position": {"x": 3, "y": -0.5}},
        ],
        "annotations": [
            {"text": "作中线 CD", "position": {"x": 5, "y": 3.5}},
        ],
        "equal_sides": [],
        "right_angles": [],
    }


@pytest.fixture
def sample_right_triangle_spec() -> dict:
    """直角三角形（含直角标记）"""
    return {
        "type": "triangle",
        "points": [
            {"name": "A", "x": 0, "y": 0},
            {"name": "B", "x": 5, "y": 0},
            {"name": "C", "x": 0, "y": 3},
        ],
        "edges": [
            {"from": "A", "to": "B", "style": "solid"},
            {"from": "B", "to": "C", "style": "solid"},
            {"from": "A", "to": "C", "style": "solid"},
        ],
        "angles": [
            {"point": "B", "arms": ["A", "C"], "value": 37, "show": True},
        ],
        "auxiliary_lines": [],
        "labels": [
            {"text": "AB = 5", "position": {"x": 2.5, "y": -0.5}},
            {"text": "AC = 3", "position": {"x": -0.7, "y": 1.5}},
            {"text": "BC = 4", "position": {"x": 3, "y": 1.8}},
        ],
        "annotations": [],
        "right_angles": [{"point": "A", "arms": ["B", "C"], "size": 0.3}],
        "equal_sides": [],
    }


@pytest.fixture
def sample_quadrilateral_spec() -> dict:
    """四边形（平行四边形）"""
    return {
        "type": "quadrilateral",
        "points": [
            {"name": "A", "x": 1, "y": 0},
            {"name": "B", "x": 5, "y": 0},
            {"name": "C", "x": 6, "y": 3},
            {"name": "D", "x": 2, "y": 3},
        ],
        "edges": [
            {"from": "A", "to": "B", "style": "solid"},
            {"from": "B", "to": "C", "style": "solid"},
            {"from": "C", "to": "D", "style": "solid"},
            {"from": "D", "to": "A", "style": "solid"},
        ],
        "angles": [],
        "auxiliary_lines": [
            {"from": "A", "to": "C", "style": "dashed", "color": "#e74c3c", "description": "对角线 AC"},
        ],
        "labels": [],
        "annotations": [],
        "equal_sides": [
            {"from": "A", "to": "B", "count": 1},
            {"from": "C", "to": "D", "count": 1},
        ],
        "right_angles": [],
    }


@pytest.fixture
def sample_questions() -> list[dict]:
    """样本题目数据"""
    return [
        {
            "id": "q_001",
            "topic": "全等三角形",
            "sub_topic": "SAS 判定",
            "stem": "已知 $\\triangle ABC$ 中，$AB = AC$，$D$ 是 $BC$ 中点。求证：$\\triangle ABD \\cong \\triangle ACD$。",
            "has_figure": True,
            "has_auxiliary_lines": True,
            "solution": "**证明：**\n\n∵ $D$ 是 $BC$ 中点\n∴ $BD = CD$（中点定义）\n\n在 $\\triangle ABD$ 和 $\\triangle ACD$ 中：\n$$\\begin{cases} AB = AC \\\\ BD = CD \\\\ AD = AD \\end{cases}$$\n∴ $\\triangle ABD \\cong \\triangle ACD$（SSS）",
            "answer": "$\\triangle ABD \\cong \\triangle ACD$",
            "difficulty": "medium",
            "source_paper": "2024年北京市中考模拟",
            "method_tags": ["全等三角形", "SSS判定"],
        },
        {
            "id": "q_002",
            "topic": "勾股定理",
            "sub_topic": "勾股定理应用",
            "stem": "在 $Rt\\triangle ABC$ 中，$\\angle A = 90°$，$AB = 3$，$AC = 4$，求 $BC$ 的长。",
            "has_figure": True,
            "has_auxiliary_lines": False,
            "solution": "在 $Rt\\triangle ABC$ 中，由勾股定理得：\n$$BC^2 = AB^2 + AC^2 = 3^2 + 4^2 = 9 + 16 = 25$$\n$$BC = 5$$",
            "answer": "$BC = 5$",
            "difficulty": "easy",
            "source_paper": "2023年上海市中考真题",
            "method_tags": ["勾股定理"],
        },
        {
            "id": "q_003",
            "topic": "一次函数",
            "sub_topic": "一次函数与几何综合",
            "stem": "已知一次函数 $y = 2x - 4$ 的图象与 $x$ 轴交于点 $A$，与 $y$ 轴交于点 $B$。求 $\\triangle AOB$ 的面积。",
            "has_figure": False,
            "has_auxiliary_lines": False,
            "solution": "令 $y = 0$，得 $2x - 4 = 0$，$x = 2$，所以 $A(2, 0)$。\n令 $x = 0$，得 $y = -4$，所以 $B(0, -4)$。\n$$S_{\\triangle AOB} = \\frac{1}{2} \\times |OA| \\times |OB| = \\frac{1}{2} \\times 2 \\times 4 = 4$$",
            "answer": "$S = 4$",
            "difficulty": "medium",
            "source_paper": "2024年广东省中考真题",
            "method_tags": ["一次函数", "坐标几何"],
        },
    ]


@pytest.fixture
def sample_categories(sample_questions) -> list[dict]:
    """样本分类数据（模拟 Pedagogy Agent 输出）"""
    return [
        {
            "topic": "全等三角形",
            "sub_topics": [
                {"name": "SAS 判定", "questions": [sample_questions[0]]},
            ],
        },
        {
            "topic": "勾股定理",
            "sub_topics": [
                {"name": "勾股定理应用", "questions": [sample_questions[1]]},
            ],
        },
        {
            "topic": "一次函数",
            "sub_topics": [
                {"name": "一次函数与几何综合", "questions": [sample_questions[2]]},
            ],
        },
    ]
