"""
QA Engineer — 几何图形绘制测试
覆盖：基本形状、辅助线、直角标记、等边标记、对比图、边界情况
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from tools.geometry_drawer import geometry_draw_tool, geometry_draw_diff_tool


class TestBasicShapes:
    """基本几何形状绘制"""

    def test_triangle_basic(self, sample_triangle_spec, tmp_path):
        """绘制基本三角形"""
        output = str(tmp_path / "triangle.png")
        result = geometry_draw_tool(sample_triangle_spec, output_path=output)

        assert "error" not in result, f"绘制失败: {result.get('error')}"
        assert os.path.exists(result["path"])
        assert result["width"] > 0
        assert result["height"] > 0

    def test_quadrilateral(self, sample_quadrilateral_spec, tmp_path):
        """绘制四边形（含对角线辅助线）"""
        output = str(tmp_path / "quad.png")
        result = geometry_draw_tool(sample_quadrilateral_spec, output_path=output, show_auxiliary=True)

        assert "error" not in result
        assert os.path.exists(result["path"])

    def test_right_triangle_with_marks(self, sample_right_triangle_spec, tmp_path):
        """绘制直角三角形（含直角标记）"""
        output = str(tmp_path / "right_triangle.png")
        result = geometry_draw_tool(sample_right_triangle_spec, output_path=output)

        assert "error" not in result
        assert os.path.exists(result["path"])


class TestAuxiliaryLines:
    """辅助线相关测试"""

    def test_auxiliary_lines_visible(self, sample_triangle_with_aux_spec, tmp_path):
        """辅助线应出现在图中"""
        output = str(tmp_path / "with_aux.png")
        result = geometry_draw_tool(sample_triangle_with_aux_spec, output_path=output, show_auxiliary=True)

        assert "error" not in result
        assert os.path.exists(result["path"])
        # 文件大小应大于纯空图（说明有内容绘制）
        assert os.path.getsize(result["path"]) > 5000

    def test_auxiliary_lines_hidden(self, sample_triangle_with_aux_spec, tmp_path):
        """show_auxiliary=False 时不应绘制辅助线"""
        output_no_aux = str(tmp_path / "no_aux.png")
        output_with_aux = str(tmp_path / "with_aux.png")

        r1 = geometry_draw_tool(sample_triangle_with_aux_spec, output_path=output_no_aux, show_auxiliary=False)
        r2 = geometry_draw_tool(sample_triangle_with_aux_spec, output_path=output_with_aux, show_auxiliary=True)

        assert "error" not in r1
        assert "error" not in r2
        # 有辅助线的文件应更大（更多绘图元素）
        assert os.path.getsize(r2["path"]) >= os.path.getsize(r1["path"])

    def test_diff_figure(self, sample_triangle_with_aux_spec, tmp_path):
        """对比图（左无辅助线，右有辅助线）"""
        output = str(tmp_path / "diff.png")
        result = geometry_draw_diff_tool(sample_triangle_with_aux_spec, output_path=output)

        assert "error" not in result
        assert os.path.exists(result["path"])


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_points(self):
        """空点集应返回错误"""
        result = geometry_draw_tool({"points": []})
        assert "error" in result

    def test_single_point(self, tmp_path):
        """单点图形"""
        spec = {
            "points": [{"name": "A", "x": 5, "y": 5}],
            "edges": [],
            "auxiliary_lines": [],
        }
        output = str(tmp_path / "single_point.png")
        result = geometry_draw_tool(spec, output_path=output)
        assert "error" not in result

    def test_large_coordinates(self, tmp_path):
        """大坐标值"""
        spec = {
            "points": [
                {"name": "A", "x": 0, "y": 0},
                {"name": "B", "x": 100, "y": 0},
                {"name": "C", "x": 50, "y": 86.6},
            ],
            "edges": [
                {"from": "A", "to": "B"},
                {"from": "B", "to": "C"},
                {"from": "A", "to": "C"},
            ],
            "auxiliary_lines": [],
        }
        output = str(tmp_path / "large.png")
        result = geometry_draw_tool(spec, output_path=output)
        assert "error" not in result

    def test_invalid_edge_reference(self, tmp_path):
        """引用不存在的点名"""
        spec = {
            "points": [{"name": "A", "x": 0, "y": 0}, {"name": "B", "x": 1, "y": 1}],
            "edges": [{"from": "A", "to": "Z"}],  # Z 不存在
            "auxiliary_lines": [],
        }
        output = str(tmp_path / "invalid_edge.png")
        result = geometry_draw_tool(spec, output_path=output)
        # 不应崩溃，只是跳过无效边
        assert "error" not in result

    def test_auto_output_path(self):
        """不指定 output_path 时应自动生成"""
        spec = {
            "points": [
                {"name": "A", "x": 0, "y": 0},
                {"name": "B", "x": 1, "y": 0},
                {"name": "C", "x": 0.5, "y": 1},
            ],
            "edges": [{"from": "A", "to": "B"}, {"from": "B", "to": "C"}, {"from": "A", "to": "C"}],
            "auxiliary_lines": [],
        }
        result = geometry_draw_tool(spec)
        assert "error" not in result
        assert os.path.exists(result["path"])
        # 清理
        os.remove(result["path"])


class TestEqualAndRightAngle:
    """等边标记和直角标记"""

    def test_equal_sides_marked(self, sample_triangle_spec, tmp_path):
        """等边标记应正确绘制"""
        output = str(tmp_path / "equal_sides.png")
        result = geometry_draw_tool(sample_triangle_spec, output_path=output)
        assert "error" not in result

    def test_right_angle_marked(self, sample_right_triangle_spec, tmp_path):
        """直角标记应正确绘制"""
        output = str(tmp_path / "right_angle.png")
        result = geometry_draw_tool(sample_right_triangle_spec, output_path=output)
        assert "error" not in result
