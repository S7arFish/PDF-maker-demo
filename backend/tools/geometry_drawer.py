"""
几何图形绘制工具 — 生产级实现
基于 Matplotlib + SymPy 绘制几何图形并叠加辅助线

增强特性：
- 支持三角形、四边形、圆、复合图形
- 辅助线虚线 + 红色高亮 + 箭头
- 直角标记（小方块）
- 等边/等腰标记（短线段）
- 自动标签避让
- 中文字体支持
"""

from pathlib import Path
from typing import Any
import hashlib
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Arc, FancyArrowPatch, Circle as MplCircle
import numpy as np

from config import settings

# 中文字体配置
plt.rcParams["font.sans-serif"] = ["SimHei", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


# ─────────────────────── 核心绘图函数 ───────────────────────


def geometry_draw_tool(
    figure_spec: dict[str, Any],
    output_path: str | None = None,
    show_auxiliary: bool = True,
    dpi: int = 200,
    figsize: tuple[float, float] = (6, 6),
) -> dict[str, Any]:
    """
    根据图形规格绘制几何图形（生产级）

    Args:
        figure_spec: 几何图形参数（来自 Geometry Agent 的输出）
        output_path: 输出图片路径
        show_auxiliary: 是否显示辅助线
        dpi: 输出分辨率
        figsize: 画布尺寸

    Returns:
        {"path": str, "width": float, "height": float}
    """
    try:
        points = {p["name"]: (float(p["x"]), float(p["y"])) for p in figure_spec.get("points", [])}
        edges = figure_spec.get("edges", [])
        angles = figure_spec.get("angles", [])
        aux_lines = figure_spec.get("auxiliary_lines", [])
        labels = figure_spec.get("labels", [])
        annotations = figure_spec.get("annotations", [])
        circles = figure_spec.get("circles", [])  # 圆形定义
        equal_sides = figure_spec.get("equal_sides", [])  # 等边标记
        right_angles = figure_spec.get("right_angles", [])  # 直角标记
        fill_regions = figure_spec.get("fill_regions", [])  # 填充区域

        if not points:
            return {"error": "没有定义任何点"}

        # 计算画布范围（含所有点、圆、辅助线端点）
        all_x, all_y = _collect_all_coords(points, aux_lines, circles)
        padding = _calc_padding(all_x, all_y)
        x_min, x_max = min(all_x) - padding, max(all_x) + padding
        y_min, y_max = min(all_y) - padding, max(all_y) + padding

        fig, ax = plt.subplots(1, 1, figsize=figsize)
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_aspect("equal")
        ax.axis("off")
        fig.patch.set_facecolor("white")

        # ① 填充区域（先画，作为背景）
        for region in fill_regions:
            _draw_fill_region(ax, points, region)

        # ② 画边
        for edge in edges:
            _draw_edge(ax, points, edge)

        # ③ 画圆
        for circ in circles:
            _draw_circle(ax, circ)

        # ④ 辅助线（虚线 + 红色）
        if show_auxiliary:
            for aux in aux_lines:
                _draw_auxiliary_line(ax, points, aux)

        # ⑤ 等边标记
        for eq in equal_sides:
            _draw_equal_mark(ax, points, eq)

        # ⑥ 直角标记
        for ra in right_angles:
            _draw_right_angle(ax, points, ra)

        # ⑦ 角度标注
        for angle_info in angles:
            _draw_angle(ax, points, angle_info)

        # ⑧ 点标记 + 标签
        _draw_points_and_labels(ax, points, x_min, x_max, y_min, y_max)

        # ⑨ 额外标注
        for label in labels:
            pos = label.get("position", {})
            ax.annotate(
                label.get("text", ""),
                (pos.get("x", 0), pos.get("y", 0)),
                fontsize=10, color="#555555", ha="center",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.7, edgecolor="none"),
                zorder=6,
            )

        for ann in annotations:
            pos = ann.get("position", {})
            ax.annotate(
                ann.get("text", ""),
                (pos.get("x", 0), pos.get("y", 0)),
                fontsize=11, color="#e74c3c", fontweight="bold", ha="center",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#ffeaea", alpha=0.8, edgecolor="#e74c3c"),
                zorder=6,
            )

        # 保存
        if output_path is None:
            spec_hash = hashlib.md5(json.dumps(figure_spec, sort_keys=True).encode()).hexdigest()[:12]
            output_path = str(Path(settings.output_dir) / f"geometry_{spec_hash}.png")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor="white", edgecolor="none", pad_inches=0.3)
        plt.close(fig)

        return {"path": output_path, "width": x_max - x_min, "height": y_max - y_min}

    except Exception as e:
        plt.close("all")
        return {"error": f"几何图形绘制失败: {str(e)}"}


def geometry_draw_diff_tool(
    figure_spec: dict[str, Any],
    output_path: str | None = None,
    dpi: int = 200,
) -> dict[str, Any]:
    """
    生成对比图：左半部分无辅助线，右半部分有辅助线
    用于教学展示"辅助线的作用"
    """
    try:
        points = {p["name"]: (float(p["x"]), float(p["y"])) for p in figure_spec.get("points", [])}
        if not points:
            return {"error": "没有定义任何点"}

        all_x, all_y = _collect_all_coords(points, figure_spec.get("auxiliary_lines", []), figure_spec.get("circles", []))
        padding = _calc_padding(all_x, all_y)
        x_min, x_max = min(all_x) - padding, max(all_x) + padding
        y_min, y_max = min(all_y) - padding, max(all_y) + padding

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))

        for ax, title, show_aux in [(ax1, "原图", False), (ax2, "添加辅助线", True)]:
            ax.set_xlim(x_min, x_max)
            ax.set_ylim(y_min, y_max)
            ax.set_aspect("equal")
            ax.axis("off")
            ax.set_title(title, fontsize=14, fontweight="bold", pad=10)

            for edge in figure_spec.get("edges", []):
                _draw_edge(ax, points, edge)
            for circ in figure_spec.get("circles", []):
                _draw_circle(ax, circ)
            if show_aux:
                for aux in figure_spec.get("auxiliary_lines", []):
                    _draw_auxiliary_line(ax, points, aux)
            for ra in figure_spec.get("right_angles", []):
                _draw_right_angle(ax, points, ra)
            for angle_info in figure_spec.get("angles", []):
                _draw_angle(ax, points, angle_info)
            _draw_points_and_labels(ax, points, x_min, x_max, y_min, y_max)

        fig.suptitle("辅助线解题示意", fontsize=16, fontweight="bold", y=0.98)
        plt.tight_layout()

        if output_path is None:
            spec_hash = hashlib.md5(json.dumps(figure_spec, sort_keys=True).encode()).hexdigest()[:12]
            output_path = str(Path(settings.output_dir) / f"geometry_diff_{spec_hash}.png")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor="white", pad_inches=0.3)
        plt.close(fig)

        return {"path": output_path}

    except Exception as e:
        plt.close("all")
        return {"error": f"对比图生成失败: {str(e)}"}


# ─────────────────────── 辅助函数 ───────────────────────


def _collect_all_coords(points: dict, aux_lines: list, circles: list) -> tuple[list, list]:
    """收集所有坐标点（包括辅助线端点和圆心）"""
    all_x = [p[0] for p in points.values()]
    all_y = [p[1] for p in points.values()]

    for aux in aux_lines:
        for key in ("from", "to"):
            name = aux.get(key)
            if name and name in points:
                all_x.append(points[name][0])
                all_y.append(points[name][1])
            elif isinstance(name, (list, tuple)) and len(name) == 2:
                all_x.append(float(name[0]))
                all_y.append(float(name[1]))

    for circ in circles:
        center = circ.get("center", {})
        if isinstance(center, dict):
            all_x.append(center.get("x", 0))
            all_y.append(center.get("y", 0))
        r = circ.get("radius", 1)
        cx = center.get("x", 0) if isinstance(center, dict) else 0
        cy = center.get("y", 0) if isinstance(center, dict) else 0
        all_x.extend([cx - r, cx + r])
        all_y.extend([cy - r, cy + r])

    return all_x, all_y


def _calc_padding(all_x: list, all_y: list) -> float:
    """根据坐标范围自适应计算 padding"""
    range_x = max(all_x) - min(all_x) if all_x else 1
    range_y = max(all_y) - min(all_y) if all_y else 1
    max_range = max(range_x, range_y, 1)
    return max(max_range * 0.25, 1.0)


def _draw_edge(ax, points: dict, edge: dict):
    """绘制边（实线/虚线）"""
    p1 = points.get(edge["from"])
    p2 = points.get(edge["to"])
    if not p1 or not p2:
        return
    style = edge.get("style", "solid")
    ls = "--" if style == "dashed" else "-" if style == "dotted" else "-"
    if style == "dotted":
        ls = ":"
    color = edge.get("color", "#333333")
    lw = edge.get("linewidth", 1.8)
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], linestyle=ls, color=color, linewidth=lw, zorder=2, solid_capstyle="round")


def _draw_auxiliary_line(ax, points: dict, aux: dict):
    """绘制辅助线（红色虚线 + 可选箭头）"""
    from_name = aux.get("from")
    to_name = aux.get("to")

    # 支持坐标直接指定或点名引用
    p1 = points.get(from_name) if isinstance(from_name, str) else None
    p2 = points.get(to_name) if isinstance(to_name, str) else None

    if p1 is None and isinstance(from_name, (list, tuple)):
        p1 = (float(from_name[0]), float(from_name[1]))
    if p2 is None and isinstance(to_name, (list, tuple)):
        p2 = (float(to_name[0]), float(to_name[1]))

    if not p1 or not p2:
        return

    color = aux.get("color", "#e74c3c")
    lw = aux.get("linewidth", 2.0)
    alpha = aux.get("alpha", 0.85)

    # 主线
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], linestyle="--", color=color, linewidth=lw, alpha=alpha, zorder=3, solid_capstyle="round")

    # 可选箭头
    if aux.get("arrow"):
        ax.annotate(
            "", xy=p2, xytext=p1,
            arrowprops=dict(arrowstyle="->", color=color, lw=lw, alpha=alpha),
            zorder=3,
        )

    # 辅助线标签
    desc = aux.get("description", "")
    if desc:
        mid_x = (p1[0] + p2[0]) / 2
        mid_y = (p1[1] + p2[1]) / 2
        offset = aux.get("label_offset", {"x": 0.3, "y": 0.3})
        ax.annotate(
            desc, (mid_x + offset.get("x", 0.3), mid_y + offset.get("y", 0.3)),
            fontsize=9, color=color, fontstyle="italic",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="#fff0f0", alpha=0.8, edgecolor=color),
            zorder=7,
        )


def _draw_circle(ax, circ: dict):
    """绘制圆"""
    center = circ.get("center", {})
    cx = center.get("x", 0)
    cy = center.get("y", 0)
    r = circ.get("radius", 1)
    color = circ.get("color", "#333333")
    lw = circ.get("linewidth", 1.5)
    style = circ.get("style", "solid")

    circle = MplCircle((cx, cy), r, fill=False, linestyle="--" if style == "dashed" else "-",
                        edgecolor=color, linewidth=lw, zorder=2)
    ax.add_patch(circle)

    # 圆心标记
    ax.plot(cx, cy, "+", color=color, markersize=8, markeredgewidth=1.5, zorder=5)

    # 标注圆心
    name = center.get("name", "O")
    ax.annotate(name, (cx, cy), textcoords="offset points", xytext=(-12, -12),
                fontsize=12, fontweight="bold", color=color, zorder=6)


def _draw_fill_region(ax, points: dict, region: dict):
    """填充区域（如三角形内部）"""
    vertex_names = region.get("vertices", [])
    coords = []
    for name in vertex_names:
        p = points.get(name)
        if p:
            coords.append(p)
    if len(coords) < 3:
        return
    color = region.get("color", "#3498db")
    alpha = region.get("alpha", 0.1)
    polygon = patches.Polygon(coords, closed=True, facecolor=color, alpha=alpha, edgecolor="none", zorder=1)
    ax.add_patch(polygon)


def _draw_equal_mark(ax, points: dict, eq: dict):
    """绘制等边标记（边中间画 1~3 条短横线）"""
    p1 = points.get(eq.get("from"))
    p2 = points.get(eq.get("to"))
    if not p1 or not p2:
        return
    count = eq.get("count", 1)  # 短横线数量

    mid_x = (p1[0] + p2[0]) / 2
    mid_y = (p1[1] + p2[1]) / 2
    # 垂直方向
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = np.sqrt(dx**2 + dy**2)
    if length < 1e-6:
        return
    nx, ny = -dy / length, dx / length  # 单位法向量

    mark_len = 0.15
    spacing = 0.12
    start_offset = -(count - 1) * spacing / 2

    for i in range(count):
        offset = start_offset + i * spacing
        mx = mid_x + offset * (dx / length)
        my = mid_y + offset * (dy / length)
        ax.plot(
            [mx - nx * mark_len, mx + nx * mark_len],
            [my - ny * mark_len, my + ny * mark_len],
            color="#333333", linewidth=1.5, zorder=4,
        )


def _draw_right_angle(ax, points: dict, ra: dict):
    """绘制直角标记（小方块）"""
    vertex_name = ra.get("point")
    arm_names = ra.get("arms", [])
    if len(arm_names) < 2:
        return
    vertex = points.get(vertex_name)
    arm1 = points.get(arm_names[0])
    arm2 = points.get(arm_names[1])
    if not all([vertex, arm1, arm2]):
        return

    size = ra.get("size", 0.25)
    # 两个方向向量
    d1 = np.array([arm1[0] - vertex[0], arm1[1] - vertex[1]])
    d2 = np.array([arm2[0] - vertex[0], arm2[1] - vertex[1]])
    d1 = d1 / (np.linalg.norm(d1) + 1e-9) * size
    d2 = d2 / (np.linalg.norm(d2) + 1e-9) * size

    v = np.array(vertex)
    sq = [v, v + d1, v + d1 + d2, v + d2]
    polygon = patches.Polygon(sq, closed=True, fill=False, edgecolor="#333333", linewidth=1.2, zorder=4)
    ax.add_patch(polygon)


def _draw_angle(ax, points: dict, angle_info: dict):
    """绘制角度弧线标注"""
    try:
        vertex_name = angle_info["point"]
        arm_names = angle_info["arms"]
        value = angle_info.get("value", 0)
        show_value = angle_info.get("show", True)

        vertex = points.get(vertex_name)
        arm1 = points.get(arm_names[0])
        arm2 = points.get(arm_names[1])
        if not all([vertex, arm1, arm2]):
            return

        angle1 = np.degrees(np.arctan2(arm1[1] - vertex[1], arm1[0] - vertex[0]))
        angle2 = np.degrees(np.arctan2(arm2[1] - vertex[1], arm2[0] - vertex[0]))

        # 确保逆时针方向
        if angle2 < angle1:
            angle2 += 360

        radius = angle_info.get("radius", 0.4)
        color = angle_info.get("color", "#e67e22")

        arc = Arc(vertex, 2 * radius, 2 * radius,
                  angle=0, theta1=angle1, theta2=angle2,
                  color=color, linewidth=1.3, zorder=4)
        ax.add_patch(arc)

        if show_value and value:
            mid_angle = np.radians((angle1 + angle2) / 2)
            label_r = radius + 0.3
            lx = vertex[0] + label_r * np.cos(mid_angle)
            ly = vertex[1] + label_r * np.sin(mid_angle)
            ax.annotate(f"{value}°", (lx, ly), fontsize=9, color=color,
                        ha="center", va="center", fontweight="bold", zorder=6)
    except Exception as e:
        import logging
        logging.getLogger(__name__).debug("角度标注绘制跳过: %s", e)


def _draw_points_and_labels(ax, points: dict, x_min, x_max, y_min, y_max):
    """绘制点标记和标签（带自动避让）"""
    range_x = x_max - x_min
    range_y = y_max - y_min

    for name, (x, y) in points.items():
        ax.plot(x, y, "o", color="#333333", markersize=5, zorder=5, markeredgecolor="white", markeredgewidth=0.8)

        # 自动选择标签方向（远离画布中心）
        cx = (x_min + x_max) / 2
        cy = (y_min + y_max) / 2
        offset_x = 10 if x >= cx else -10
        offset_y = 10 if y >= cy else -10
        ha = "left" if x >= cx else "right"

        ax.annotate(
            name, (x, y), textcoords="offset points",
            xytext=(offset_x, offset_y), fontsize=13, fontweight="bold",
            fontfamily="serif", ha=ha,
            bbox=dict(boxstyle="round,pad=0.1", facecolor="white", alpha=0.8, edgecolor="none"),
            zorder=6,
        )
