"""
🖨️ Typesetting Agent — 风格克隆与 PDF 生成
负责分析参考模板风格、生成 HTML 模板、渲染最终 PDF
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from llm_factory import create_llm

from models.state import AgentState, StyleTemplate
from config import settings
from tools.pdf_renderer import render_html, pdf_render_tool


# 风格分析提示词
STYLE_ANALYSIS_PROMPT = """分析以下 PDF 模板的排版风格特征，提取以下参数：
- 字体家族（正文、标题）
- 字号（正文、标题）
- 行高
- 页边距
- 题目缩进方式
- 题目间距
- 页眉/页脚内容
- 主色调

请以 JSON 格式输出，格式如下：
```json
{
    "font_family": "SimSun",
    "font_size": "12pt",
    "title_font_family": "SimHei",
    "title_font_size": "18pt",
    "line_height": 1.6,
    "margin_top": "2cm",
    "margin_bottom": "2cm",
    "margin_left": "2.5cm",
    "margin_right": "2.5cm",
    "question_indent": "2em",
    "spacing_between_questions": "1.5em",
    "color_primary": "#333333",
    "color_accent": "#1a5276",
    "header_text": "页眉文字",
    "footer_text": "页脚文字"
}
```

如果无法确定某个参数，使用默认值。"""


async def typesetting_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Typesetting 节点：风格克隆 + HTML 渲染 + PDF 生成

    输入: AgentState（questions, template_file_paths）
    输出: 更新后的 AgentState（style_template, html_content, output_pdf_path, progress）
    """
    questions = state.get("questions", [])
    categories = state.get("raw_questions", [])  # 分类结构
    user_input = state.get("user_input", {})
    template_paths = state.get("template_file_paths", [])

    updates = {
        "current_agent": "typesetting",
        "progress": 82.0,
        "message": "正在排版生成 PDF...",
    }

    if not questions:
        # 终态必须显式设置为 failed，否则任务停留在 running，前端永久卡在 82%
        upstream_errors = state.get("errors", [])
        updates["errors"] = upstream_errors + ["没有可排版的题目"]
        updates["status"] = "failed"
        updates["message"] = (
            "排版失败：" + "；".join(upstream_errors) if upstream_errors
            else "排版失败：上游未生成有效题目（请检查检索/教研环节，并确认已配置可用的 LLM API Key）"
        )
        return updates

    # === Step 1: 分析风格模板 ===
    style_dict = {}
    if template_paths:
        updates["message"] = "正在分析参考模板风格..."
        style_dict = await _analyze_style(template_paths)

    style = StyleTemplate(**style_dict) if style_dict else StyleTemplate()
    updates["style_template"] = style.model_dump()
    updates["progress"] = 88.0

    # === Step 2: 构建排版用的分类数据 ===
    if categories and isinstance(categories, list) and categories and isinstance(categories[0], dict) and "topic" in categories[0]:
        # 已经是 Pedagogy Agent 输出的分类结构
        render_categories = categories
    else:
        # 扁平 questions → 按 topic 分组
        render_categories = _group_questions(questions)

    # === Step 3: 渲染 HTML ===
    title = user_input.get("title", f"{user_input.get('grade', '初二')}数学学案 — {user_input.get('topic', '')}")
    updates["message"] = "正在渲染 HTML..."
    html = render_html(title=title, categories=render_categories, style=style.model_dump())
    updates["html_content"] = html
    updates["progress"] = 92.0

    # === Step 4: 生成 PDF ===
    # WeasyPrint 是同步阻塞调用，放到线程里执行，避免冻结事件循环（含 SSE 进度轮询）
    updates["message"] = "正在生成 PDF..."
    import asyncio
    pdf_result = await asyncio.to_thread(pdf_render_tool, html_content=html, title=title)

    if "error" in pdf_result:
        # 终态必须显式设置为 failed，否则任务停留在 running，前端永久卡住
        updates["errors"] = state.get("errors", []) + [pdf_result["error"]]
        updates["status"] = "failed"
        updates["message"] = f"PDF 生成失败: {pdf_result['error']}"
    else:
        updates["output_pdf_path"] = pdf_result["path"]
        updates["progress"] = 100.0
        updates["status"] = "completed"
        updates["message"] = f"PDF 生成完成！文件大小: {pdf_result['size_kb']} KB"

    return updates


async def _analyze_style(template_paths: list[str]) -> dict:
    """分析参考模板的排版风格"""
    try:
        # 尝试从已有模板 PDF 中提取文本（简化版：用 PyMuPDF 提取文本描述）
        import fitz  # PyMuPDF

        template_texts = []
        for path in template_paths[:2]:  # 最多分析 2 个模板
            if not Path(path).exists():
                continue
            doc = fitz.open(path)
            text = ""
            for page in doc[:3]:  # 只取前 3 页
                text += page.get_text()
            template_texts.append(text[:2000])
            doc.close()

        if not template_texts:
            return {}

        # 用 LLM 分析风格
        llm = create_llm(temperature=0.2, max_tokens=1024)

        combined_text = "\n---\n".join(template_texts)
        response = await asyncio.wait_for(
            llm.ainvoke([
                SystemMessage(content=STYLE_ANALYSIS_PROMPT),
                HumanMessage(content=f"以下是参考模板的文本内容：\n\n{combined_text}"),
            ]),
            timeout=30,
        )

        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        return json.loads(content.strip())

    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("风格模板分析失败，使用默认风格: %s", e)
        return {}


def _group_questions(questions: list[dict]) -> list[dict]:
    """将扁平题目列表按 topic 分组"""
    groups = {}
    for q in questions:
        topic = q.get("topic", "其他")
        if topic not in groups:
            groups[topic] = {}
        sub = q.get("sub_topic", "综合")
        if sub not in groups[topic]:
            groups[topic][sub] = []
        groups[topic][sub].append(q)

    categories = []
    for topic, subs in groups.items():
        categories.append({
            "topic": topic,
            "sub_topics": [
                {"name": name, "questions": qs}
                for name, qs in subs.items()
            ],
        })
    return categories
