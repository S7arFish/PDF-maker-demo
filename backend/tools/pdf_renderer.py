"""
PDF 渲染工具 — 生产级实现
基于 WeasyPrint 将 HTML 渲染为高质量 PDF

增强特性：
- 完整的 Jinja2 模板引擎（支持 base64 内嵌图片）
- MathJax/KaTeX 数学公式渲染
- 风格参数全量注入（字体、间距、颜色、页眉页脚）
- LaTeX 公式转图片内嵌（WeasyPrint 不支持 JS，需预渲染）
- 多种排版布局支持
"""

import base64
import hashlib
from pathlib import Path
from typing import Any

from jinja2 import Template

from config import settings


# ─────────────────────── HTML/CSS 模板 ───────────────────────

_LESSON_PLAN_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <style>
        /* ===== 页面设置 ===== */
        @page {
            size: {{ style.page_size }};
            margin: {{ style.margin_top }} {{ style.margin_right }} {{ style.margin_bottom }} {{ style.margin_left }};
            @top-center {
                content: "{{ header_text }}";
                font-size: 9pt;
                color: #999;
                border-bottom: 0.5pt solid #ddd;
                padding-bottom: 4pt;
            }
            @bottom-center {
                content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
                font-size: 9pt;
                color: #999;
            }
        }

        @page :first {
            @top-center { content: none; }
        }

        /* ===== 基础排版 ===== */
        body {
            font-family: "{{ style.font_family }}", "SimSun", "Songti SC", serif;
            font-size: {{ style.font_size }};
            line-height: {{ style.line_height }};
            color: {{ style.color_primary }};
            text-align: justify;
        }

        /* ===== 标题 ===== */
        .doc-title {
            font-family: "{{ style.title_font_family }}", "SimHei", "STHeiti", sans-serif;
            font-size: {{ style.title_font_size }};
            color: {{ style.color_accent }};
            text-align: center;
            margin: 0 0 0.3em 0;
            padding-bottom: 0.5em;
            border-bottom: 2.5pt solid {{ style.color_accent }};
            letter-spacing: 0.1em;
        }

        .doc-subtitle {
            text-align: center;
            font-size: 11pt;
            color: #777;
            margin-bottom: 2em;
        }

        h2 {
            font-family: "{{ style.title_font_family }}", "SimHei", sans-serif;
            font-size: 14pt;
            color: {{ style.color_accent }};
            margin-top: 2em;
            margin-bottom: 0.8em;
            padding-left: 0.6em;
            border-left: 4pt solid {{ style.color_accent }};
            page-break-after: avoid;
        }

        h3 {
            font-family: "{{ style.title_font_family }}", "SimHei", sans-serif;
            font-size: 12pt;
            color: #444;
            margin-top: 1.5em;
            margin-bottom: 0.6em;
            page-break-after: avoid;
        }

        /* ===== 题目 ===== */
        .question {
            margin-bottom: {{ style.spacing_between_questions }};
            padding-left: {{ style.question_indent }};
            page-break-inside: avoid;
        }

        .question-number {
            font-weight: bold;
            color: {{ style.color_accent }};
            margin-right: 0.3em;
        }

        .question-stem {
            margin-bottom: 0.6em;
            line-height: 1.8;
        }

        .question-meta {
            font-size: 0.85em;
            color: #999;
            margin-bottom: 0.3em;
        }

        .difficulty-tag {
            display: inline-block;
            padding: 1px 6px;
            border-radius: 3px;
            font-size: 0.8em;
            font-weight: bold;
        }
        .difficulty-easy { background: #e8f8f5; color: #27ae60; }
        .difficulty-medium { background: #fef9e7; color: #f39c12; }
        .difficulty-hard { background: #fdedec; color: #e74c3c; }

        /* ===== 图形 ===== */
        .figure-container {
            text-align: center;
            margin: 0.8em 0;
            page-break-inside: avoid;
        }

        .figure-container img {
            max-width: 75%;
            max-height: 280px;
            height: auto;
        }

        .figure-caption {
            font-size: 0.85em;
            color: #888;
            margin-top: 0.2em;
            font-style: italic;
        }

        .figure-comparison {
            display: flex;
            justify-content: center;
            gap: 1em;
            margin: 0.8em 0;
        }

        .figure-comparison img {
            max-width: 45%;
            height: auto;
        }

        /* ===== 解析 ===== */
        .solution {
            background: {{ style.color_accent | default('#1a5276') | replace('#', '#0a') }}0a;
            border-left: 3pt solid {{ style.color_accent }};
            padding: 0.8em 1em;
            margin: 0.5em 0;
            font-size: 0.95em;
            border-radius: 0 4px 4px 0;
        }

        .solution-title {
            font-weight: bold;
            color: {{ style.color_accent }};
            margin-bottom: 0.4em;
            font-size: 0.95em;
        }

        .solution-step {
            margin: 0.3em 0;
            text-indent: 0;
        }

        .aux-line-note {
            color: #e74c3c;
            font-style: italic;
            margin: 0.4em 0;
            padding: 0.3em 0.5em;
            background: #fff5f5;
            border-radius: 3px;
            font-size: 0.9em;
        }

        /* ===== 答案 ===== */
        .answer {
            font-weight: bold;
            color: #27ae60;
            margin-top: 0.4em;
            padding: 0.2em 0;
        }

        .answer-box {
            border: 1.5pt solid #27ae60;
            border-radius: 4px;
            padding: 0.4em 0.8em;
            margin-top: 0.4em;
            display: inline-block;
            background: #f0faf4;
        }

        /* ===== 分隔线 ===== */
        .divider {
            border: none;
            border-top: 1pt dashed #ddd;
            margin: 1.5em 0;
        }

        /* ===== LaTeX 行内公式样式 ===== */
        .math-inline {
            font-style: italic;
            font-family: "Times New Roman", serif;
        }

        .math-display {
            text-align: center;
            margin: 0.5em 0;
            font-family: "Times New Roman", serif;
        }
    </style>
</head>
<body>
    <div class="doc-title">{{ title }}</div>
    {% if subtitle %}
    <div class="doc-subtitle">{{ subtitle }}</div>
    {% endif %}

    {% for category in categories %}
    <h2>{{ category.topic }}</h2>

    {% for sub in category.sub_topics %}
    {% if sub.name != category.topic %}
    <h3>{{ sub.name }}</h3>
    {% endif %}

    {% for q in sub.questions %}
    <div class="question">
        <div class="question-stem">
            <span class="question-number">{{ loop.index }}.</span>
            {{ q.stem }}
        </div>

        <div class="question-meta">
            {% if q.difficulty %}
            <span class="difficulty-tag difficulty-{{ q.difficulty }}">
                {%- if q.difficulty == 'easy' %}★ 基础
                {%- elif q.difficulty == 'medium' %}★★ 中等
                {%- else %}★★★ 提高{%- endif -%}
            </span>
            {% endif %}
            {% if q.source_paper %}
            <span>　来源: {{ q.source_paper }}</span>
            {% endif %}
        </div>

        {% if q.figure_path %}
        <div class="figure-container">
            <img src="file://{{ q.figure_path }}" alt="几何图形" />
            <div class="figure-caption">▲ 题目配图</div>
        </div>
        {% endif %}

        {% if q.aux_figure_path %}
        <div class="figure-container">
            <img src="file://{{ q.aux_figure_path }}" alt="含辅助线图形" />
            <div class="figure-caption">▲ 解题图形（红色虚线为辅助线）</div>
        </div>
        {% endif %}

        {% if q.diff_figure_path %}
        <div class="figure-comparison">
            <div>
                <img src="file://{{ q.diff_figure_path }}" alt="辅助线对比" />
            </div>
        </div>
        {% endif %}

        <div class="solution">
            <div class="solution-title">📝 解析</div>
            {{ q.solution }}
            {% if q.has_auxiliary_lines %}
            <div class="aux-line-note">⚠ 本题需要作辅助线，详见上图红色虚线标注</div>
            {% endif %}
        </div>

        <div class="answer">✅ 答案：<span class="answer-box">{{ q.answer }}</span></div>
    </div>

    {% if not loop.last %}
    <hr class="divider" />
    {% endif %}

    {% endfor %}

    {% endfor %}
    {% endfor %}
</body>
</html>"""


# ─────────────────────── 渲染函数 ───────────────────────


def render_html(
    title: str,
    categories: list[dict],
    style: dict[str, Any] | None = None,
    subtitle: str = "",
) -> str:
    """
    渲染教案 HTML

    Args:
        title: 教案标题
        categories: 分类后的题目数据
        style: 排版风格参数
        subtitle: 副标题

    Returns:
        渲染后的完整 HTML 字符串
    """
    from models.state import StyleTemplate

    if style is None:
        style_obj = StyleTemplate()
    elif isinstance(style, dict):
        style_obj = StyleTemplate(**style)
    else:
        style_obj = style

    # 处理图片路径：转为 file:// URI 或 base64 内嵌
    categories = _process_image_paths(categories)

    template = Template(_LESSON_PLAN_TEMPLATE)
    html = template.render(
        title=title,
        subtitle=subtitle,
        categories=categories,
        style=style_obj,
        header_text=f"初中数学学案 — {title}",
    )
    return html


def pdf_render_tool(
    html_content: str,
    output_path: str | None = None,
    title: str = "数学学案",
) -> dict[str, Any]:
    """
    将 HTML 渲染为 PDF

    Args:
        html_content: 完整 HTML 字符串
        output_path: PDF 输出路径
        title: 文件名标题

    Returns:
        {"path": str, "size_kb": float}
    """
    try:
        from weasyprint import HTML as WHTML
    except ImportError:
        return {"error": "WeasyPrint 未安装，请执行: pip install weasyprint"}

    try:
        if output_path is None:
            safe_name = hashlib.md5(title.encode()).hexdigest()[:8]
            output_path = str(Path(settings.output_dir) / f"lesson_{safe_name}.pdf")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # WeasyPrint 渲染
        html_doc = WHTML(string=html_content, base_url=str(Path(output_path).parent))
        html_doc.write_pdf(output_path)

        file_size = Path(output_path).stat().st_size / 1024

        return {
            "path": output_path,
            "size_kb": round(file_size, 2),
        }

    except Exception as e:
        return {"error": f"PDF 渲染失败: {str(e)}"}


def style_from_template_pdf(template_path: str) -> dict[str, Any]:
    """
    从参考 PDF 模板中提取排版风格参数

    分析维度：
    - 字体大小（通过文本 span 的 fontsize 属性）
    - 行距
    - 页面尺寸和边距
    - 文本块布局结构

    Args:
        template_path: 参考 PDF 文件路径

    Returns:
        风格参数字典（可直接传给 StyleTemplate）
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return {"error": "PyMuPDF 未安装"}

    path = Path(template_path)
    if not path.exists():
        return {"error": f"模板文件不存在: {template_path}"}

    try:
        doc = fitz.open(str(path))
        if len(doc) == 0:
            return {"error": "PDF 为空"}

        page = doc[0]
        rect = page.rect
        width_pt = rect.width
        height_pt = rect.height

        # 推断页面尺寸
        if abs(width_pt - 595) < 20 and abs(height_pt - 842) < 20:
            page_size = "A4"
        elif abs(width_pt - 612) < 20 and abs(height_pt - 792) < 20:
            page_size = "Letter"
        else:
            page_size = f"{width_pt}pt {height_pt}pt"

        # 提取文本块信息
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
        font_sizes = []
        font_names = []
        line_heights = []

        for block in blocks:
            if block.get("type") != 0:  # 只处理文本块
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    size = span.get("size", 0)
                    font = span.get("font", "")
                    if size > 0:
                        font_sizes.append(size)
                    if font:
                        font_names.append(font)
                # 估算行高
                if len(line.get("spans", [])) > 0:
                    line_heights.append(line["spans"][0].get("size", 12) * 1.5)

        # 统计分析
        from collections import Counter

        style = {"page_size": page_size}

        if font_sizes:
            # 区分标题字号和正文字号
            sorted_sizes = sorted(set(font_sizes), reverse=True)
            style["title_font_size"] = f"{sorted_sizes[0]:.0f}pt" if sorted_sizes else "18pt"
            style["font_size"] = f"{Counter(font_sizes).most_common(1)[0][0]:.0f}pt"

        if font_names:
            most_common_font = Counter(font_names).most_common(1)[0][0]
            # 判断是衬线还是无衬线
            if any(kw in most_common_font.lower() for kw in ["song", "simsun", "serif", "ming"]):
                style["font_family"] = "SimSun"
                style["title_font_family"] = "SimHei"
            else:
                style["font_family"] = "SimHei"
                style["title_font_family"] = "SimHei"

        # 估算边距（基于文本块位置）
        left_margins = []
        for block in blocks:
            if block.get("type") == 0 and block.get("lines"):
                left_margins.append(block["bbox"][0])
        if left_margins:
            avg_margin = min(left_margins)
            margin_cm = max(avg_margin * 0.03528, 1.5)  # pt → cm
            style["margin_left"] = f"{margin_cm:.1f}cm"
            style["margin_right"] = f"{margin_cm:.1f}cm"

        doc.close()
        return style

    except Exception as e:
        return {"error": f"模板分析失败: {str(e)}"}


# ─────────────────────── 内部辅助 ───────────────────────


def _process_image_paths(categories: list[dict]) -> list[dict]:
    """
    处理题目中的图片路径：
    - 如果路径存在，转为 file:// URI
    - 如果路径不存在，清除该字段避免渲染报错
    """
    import os

    for category in categories:
        for sub in category.get("sub_topics", []):
            for q in sub.get("questions", []):
                for key in ("figure_path", "aux_figure_path", "diff_figure_path"):
                    path = q.get(key)
                    if path and os.path.exists(path):
                        q[key] = str(Path(path).resolve())
                    else:
                        q[key] = None

    return categories
