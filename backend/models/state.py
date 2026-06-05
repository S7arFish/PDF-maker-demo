"""
LangGraph Agent State 定义
贯穿整个 Multi-Agent 流水线的核心状态数据结构
"""

from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field


class FigureSpec(BaseModel):
    """几何图形规格定义"""
    type: Literal["triangle", "quadrilateral", "circle", "composite"] = "triangle"
    points: list[dict] = Field(default_factory=list)  # [{"name": "A", "x": 0, "y": 0}, ...]
    edges: list[dict] = Field(default_factory=list)    # [{"from": "A", "to": "B"}, ...]
    angles: list[dict] = Field(default_factory=list)   # [{"point": "B", "arms": ["A", "C"], "value": 60}]
    labels: list[dict] = Field(default_factory=list)   # 额外标注
    auxiliary_lines: list[dict] = Field(default_factory=list)  # 辅助线定义
    annotations: list[dict] = Field(default_factory=list)     # 文字标注


class Question(BaseModel):
    """单道题目的完整结构"""
    id: str = ""
    source: Literal["web", "local_db", "ocr"] = "web"
    topic: str = ""                          # 知识点标签
    sub_topic: str = ""                      # 子知识点
    stem: str = ""                           # 题干 (含 LaTeX)
    figure_spec: FigureSpec | None = None    # 几何图形参数
    has_figure: bool = False                 # 是否有配图
    has_auxiliary_lines: bool = False         # 解析中是否需要辅助线
    solution: str = ""                       # 详细解析 (含 LaTeX)
    answer: str = ""                         # 最终答案
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    figure_path: str | None = None           # 原始图形路径
    aux_figure_path: str | None = None       # 带辅助线的图形路径
    source_paper: str = ""                   # 来源试卷名称
    method_tags: list[str] = Field(default_factory=list)  # 解法标签


class StyleTemplate(BaseModel):
    """排版风格模板参数"""
    font_family: str = "SimSun"              # 正文字体
    font_size: str = "12pt"                  # 正文字号
    title_font_family: str = "SimHei"        # 标题字体
    title_font_size: str = "18pt"            # 标题字号
    header_html: str = ""                    # 页眉 HTML
    footer_html: str = ""                    # 页脚 HTML
    question_indent: str = "2em"             # 题目缩进
    line_height: float = 1.6                 # 行高
    margin_top: str = "2cm"
    margin_bottom: str = "2cm"
    margin_left: str = "2.5cm"
    margin_right: str = "2.5cm"
    color_primary: str = "#333333"
    color_accent: str = "#1a5276"
    spacing_between_questions: str = "1.5em"
    page_size: str = "A4"


class AgentState(BaseModel):
    """Multi-Agent 流水线的全局状态"""
    task_id: str = ""
    user_input: dict = Field(default_factory=dict)

    # 数据源
    data_source: Literal["web", "local_db", "ocr"] = "web"
    paper_file_path: str | None = None       # 上传试卷路径
    template_file_paths: list[str] = Field(default_factory=list)  # 风格模板路径

    # 题目数据
    raw_questions: list[dict] = Field(default_factory=list)  # 原始提取数据
    questions: list[Question] = Field(default_factory=list)   # 结构化题目

    # 排版
    style_template: StyleTemplate = Field(default_factory=StyleTemplate)
    html_content: str = ""                   # 渲染后的 HTML

    # 输出
    output_pdf_path: str = ""

    # 流程控制
    current_agent: str = ""
    errors: list[str] = Field(default_factory=list)
    progress: float = 0.0
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    message: str = ""                        # 当前状态消息
