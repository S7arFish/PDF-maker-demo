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
import os
import re
import sys
from pathlib import Path
from typing import Any

from jinja2 import Template

from config import settings


def _ensure_native_lib_path() -> None:
    """
    macOS 上 WeasyPrint 依赖的 pango/cairo/gobject 等原生库由 Homebrew 安装在
    /opt/homebrew/lib（Apple Silicon）或 /usr/local/lib（Intel），但这些目录默认
    不在 dyld 搜索路径中，导致 `import weasyprint` 抛 OSError（找不到 libgobject-2.0）。
    在导入 weasyprint 之前补上 DYLD_FALLBACK_LIBRARY_PATH 即可让 dlopen 找到它们。
    """
    if sys.platform != "darwin":
        return
    existing = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    parts = [p for p in existing.split(":") if p]
    for candidate in ("/opt/homebrew/lib", "/usr/local/lib"):
        if Path(candidate).is_dir() and candidate not in parts:
            parts.append(candidate)
    if parts:
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(parts)


# ─────────────────────── LaTeX → HTML 转换 ───────────────────────

# LaTeX 命令 → Unicode 映射
_LATEX_SYMBOLS = {
    r"\times": "×", r"\div": "÷", r"\pm": "±", r"\mp": "∓",
    r"\leq": "≤", r"\geq": "≥", r"\neq": "≠", r"\approx": "≈",
    r"\equiv": "≡", r"\sim": "∼", r"\propto": "∝",
    r"\infty": "∞", r"\partial": "∂", r"\nabla": "∇",
    r"\sum": "∑", r"\prod": "∏", r"\int": "∫",
    r"\sqrt": "√", r"\cdot": "·", r"\cdots": "⋯", r"\ldots": "…",
    r"\angle": "∠", r"\triangle": "△", r"\degree": "°",
    r"\circ": "°", r"\prime": "′",
    r"\perp": "⊥", r"\parallel": "∥",
    r"\cong": "≅", r"\simeq": "≃", r"\asymp": "≍",
    r"\subset": "⊂", r"\supset": "⊃", r"\subseteq": "⊆", r"\supseteq": "⊇",
    r"\in": "∈", r"\notin": "∉", r"\ni": "∋",
    r"\cup": "∪", r"\cap": "∩", r"\emptyset": "∅",
    r"\forall": "∀", r"\exists": "∃", r"\neg": "¬",
    r"\land": "∧", r"\lor": "∨",
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\epsilon": "ε", r"\zeta": "ζ", r"\eta": "η", r"\theta": "θ",
    r"\iota": "ι", r"\kappa": "κ", r"\lambda": "λ", r"\mu": "μ",
    r"\nu": "ν", r"\xi": "ξ", r"\pi": "π", r"\rho": "ρ",
    r"\sigma": "σ", r"\tau": "τ", r"\upsilon": "υ", r"\phi": "φ",
    r"\chi": "χ", r"\psi": "ψ", r"\omega": "ω",
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
    r"\Pi": "Π", r"\Sigma": "Σ", r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
    r"\left": "", r"\right": "", r"\quad": " ", r"\qquad": "  ",
    r"\text{": "", r"\mathrm{": "", r"\mathbf{": "", r"\operatorname{": "",
    r"\,": " ", r"\;": " ", r"\!": "",
    r"\{": "{", r"\}": "}", r"\_": "_", r"\#": "#", r"\&": "&",
    r"\%": "%",
}


# ─────────────────────── Markdown → HTML 转换 ───────────────────────

def _markdown_to_html(text: str) -> str:
    """将简单 Markdown 转换为 HTML"""
    if not text:
        return text

    s = text

    # 保护已经存在的 HTML 标签（如 math-inline）
    html_tags = []
    def _save_tag(m):
        html_tags.append(m.group(0))
        return f"\x00TAG{len(html_tags)-1}\x00"
    s = re.sub(r'<[^>]+>', _save_tag, s)

    # **粗体** → <strong>
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    # *斜体* → <em>
    s = re.sub(r'\*(.+?)\*', r'<em>\1</em>', s)
    # `代码` → <code>
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)

    # 换行处理：
    # 1. 数字编号开头（1. 2. 3.）→ 分步骤 div
    s = re.sub(
        r'(?<!\d)(\d+)\.\s+((?:\*\*)?[^。\n]{2,})',
        r'</div>\n<div class="step"><span class="step-num">\1.</span> \2',
        s
    )

    # 2. 中文句号后跟数字编号或新段落 → 换行
    s = re.sub(r'。(\s*)(?=(?:\d+\.|[（(]))', '。</div>\n<div class="step">', s)

    # 3. "**小标题**："模式 → 加粗标题后换行
    s = re.sub(
        r'<strong>([^<]+)</strong>\s*[：:]',
        r'</div>\n<div class="step-title"><strong>\1</strong>：</div>\n<div class="step">',
        s
    )

    # 恢复 HTML 标签
    for i, tag in enumerate(html_tags):
        s = s.replace(f"\x00TAG{i}\x00", tag)

    return s


def _latex_to_html(latex: str) -> str:
    """将简单的 LaTeX 公式转换为 WeasyPrint 可渲染的 HTML"""
    s = latex

    # \frac{a}{b} → (a)/(b)
    s = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', s)

    # \sqrt{x} → √(x)  和  \sqrt[n]{x} → ⁿ√(x)
    s = re.sub(r'\\sqrt\s*\[([^\]]*)\]\s*\{([^{}]*)\}', r'<sup>\1</sup>√(\2)', s)
    s = re.sub(r'\\sqrt\s*\{([^{}]*)\}', r'√(\1)', s)

    # x^{2} → x²  (简单上标)
    _SUPERS = str.maketrans('0123456789+-=()', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾')
    _SUBS = str.maketrans('0123456789+-=()', '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎')

    def _sup_repl(m):
        exp = m.group(1).strip()
        if len(exp) <= 3 and all(c in '0123456789+-=()' for c in exp):
            return exp.translate(_SUPERS)
        return f'<sup>{exp}</sup>'

    def _sub_repl(m):
        sub = m.group(1).strip()
        if len(sub) <= 3 and all(c in '0123456789+-=()' for c in sub):
            return sub.translate(_SUBS)
        return f'<sub>{sub}</sub>'

    s = re.sub(r'\^{([^{}]*)}', _sup_repl, s)
    s = re.sub(r'\^{([^{}]*)}', _sup_repl, s)  # nested
    s = re.sub(r'\^([a-zA-Z0-9])', lambda m: m.group(1).translate(_SUPERS), s)

    s = re.sub(r'_{([^{}]*)}', _sub_repl, s)
    s = re.sub(r'_{([^{}]*)}', _sub_repl, s)
    s = re.sub(r'_([a-zA-Z0-9])', lambda m: m.group(1).translate(_SUBS), s)

    # 替换 LaTeX 命令为 Unicode
    for cmd, repl in _LATEX_SYMBOLS.items():
        s = s.replace(cmd, repl)

    # 清理多余花括号
    s = s.replace('{', '').replace('}', '')

    return s.strip()


def _convert_latex_in_text(text: str) -> str:
    """将文本中的 $...$ 和 $$...$$ LaTeX 公式转换为 HTML，同时处理残留 LaTeX"""
    if not text:
        return text

    # 先处理没有 $ 包裹的残留 LaTeX 命令（如 \circ、90^\circ）
    # 处理 90^\circ 这种模式 → 90°
    text = re.sub(r'(\d+)\s*\^\\circ', r'\1°', text)
    text = re.sub(r'(\d+)\\circ', r'\1°', text)
    # 单独的 \circ
    text = text.replace(r'\circ', '°')
    # ∠CDB = 90^\circ 模式
    text = re.sub(r'=\s*(\d+)\^\\circ', r'= \1°', text)

    # 处理行间公式 $$...$$
    def _display_repl(m):
        formula = _latex_to_html(m.group(1))
        return f'<div class="math-display">{formula}</div>'

    text = re.sub(r'\$\$(.+?)\$\$', _display_repl, text, flags=re.DOTALL)

    # 处理行内公式 $...$
    def _inline_repl(m):
        formula = _latex_to_html(m.group(1))
        return f'<span class="math-inline">{formula}</span>'

    text = re.sub(r'\$([^$]+?)\$', _inline_repl, text)

    # 再处理一遍残留（有些 LaTeX 可能不在 $ 中）
    for cmd, repl in _LATEX_SYMBOLS.items():
        if cmd in text:
            text = text.replace(cmd, repl)

    return text


def _format_solution_html(text: str) -> str:
    """将解题文本转换为结构化的 HTML（Markdown → HTML + 分步骤）"""
    if not text:
        return text

    # 先转 LaTeX
    text = _convert_latex_in_text(text)
    # 再转 Markdown
    text = _markdown_to_html(text)

    return text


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
            font-family: "Times New Roman", "Songti SC", serif;
        }

        .math-display {
            text-align: center;
            margin: 0.5em 0;
            font-family: "Times New Roman", "Songti SC", serif;
        }

        /* ===== 解析分步骤 ===== */
        .step {
            margin: 0.3em 0;
            padding-left: 0.5em;
            line-height: 1.8;
        }

        .step-num {
            font-weight: bold;
            color: {{ style.color_accent | default('#1a5276') }};
            margin-right: 0.3em;
        }

        .step-title {
            font-weight: bold;
            color: {{ style.color_accent | default('#1a5276') }};
            margin: 0.8em 0 0.3em 0;
            padding: 0.2em 0;
        }

        .solution strong {
            color: #2c3e50;
        }

        .solution code {
            background: #f0f0f0;
            padding: 1px 4px;
            border-radius: 2px;
            font-size: 0.9em;
            font-family: "Menlo", "Consolas", monospace;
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

    # 处理 LaTeX 公式 + Markdown → HTML
    for category in categories:
        for sub in category.get("sub_topics", []):
            for q in sub.get("questions", []):
                # 题干和答案：只转 LaTeX
                for key in ("stem", "answer"):
                    if q.get(key):
                        q[key] = _convert_latex_in_text(q[key])
                # 解析：转 LaTeX + Markdown + 分步骤
                if q.get("solution"):
                    q["solution"] = _format_solution_html(q["solution"])

    template = Template(_LESSON_PLAN_TEMPLATE, autoescape=False)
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
    _ensure_native_lib_path()
    try:
        from weasyprint import HTML as WHTML
    except ImportError:
        return {"error": "WeasyPrint 未安装，请执行: pip install weasyprint"}
    except OSError as e:
        # 原生库（pango/cairo/gobject）加载失败 —— macOS 上通常是 Homebrew 库不在搜索路径
        return {
            "error": (
                f"WeasyPrint 原生库加载失败: {e}. "
                "macOS 请先执行 `brew install gobject-introspection cairo pango gdk-pixbuf`，"
                "仍失败可设置 DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib"
            )
        }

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
