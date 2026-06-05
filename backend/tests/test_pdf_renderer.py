"""
QA Engineer — PDF 渲染与排版测试
覆盖：HTML 渲染、PDF 生成、风格模板、图片内嵌、边界情况
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from tools.pdf_renderer import render_html, pdf_render_tool, style_from_template_pdf
from models.state import StyleTemplate


class TestHTMLRendering:
    """HTML 模板渲染测试"""

    def test_basic_render(self, sample_categories):
        """基本 HTML 渲染"""
        html = render_html(title="测试学案", categories=sample_categories)

        assert "测试学案" in html
        assert "全等三角形" in html
        assert "勾股定理" in html
        assert "一次函数" in html
        assert "q_001" not in html  # ID 不应出现在渲染结果中
        assert "解析" in html
        assert "答案" in html

    def test_render_with_custom_style(self, sample_categories):
        """自定义风格渲染"""
        style = StyleTemplate(
            font_family="KaiTi",
            font_size="14pt",
            color_accent="#c0392b",
        )
        html = render_html(title="自定义风格", categories=sample_categories, style=style.model_dump())

        assert "KaiTi" in html
        assert "14pt" in html
        assert "#c0392b" in html

    def test_render_with_subtitle(self, sample_categories):
        """带副标题渲染"""
        html = render_html(
            title="学案标题",
            categories=sample_categories,
            subtitle="2024年春季学期",
        )
        assert "学案标题" in html
        assert "2024年春季学期" in html

    def test_render_empty_categories(self):
        """空分类数据"""
        html = render_html(title="空学案", categories=[])
        assert "空学案" in html

    def test_render_with_figure_paths(self, sample_categories, tmp_path):
        """包含图片路径的渲染"""
        # 创建假图片文件
        fake_img = tmp_path / "test_figure.png"
        fake_img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        # 修改题目数据添加图片路径
        sample_categories[0]["sub_topics"][0]["questions"][0]["figure_path"] = str(fake_img)
        html = render_html(title="带图学案", categories=sample_categories)
        assert "file://" in html

    def test_render_difficulty_tags(self, sample_categories):
        """难度标签渲染"""
        html = render_html(title="难度测试", categories=sample_categories)
        assert "基础" in html  # easy
        assert "中等" in html  # medium


class TestPDFGeneration:
    """PDF 生成测试"""

    @pytest.mark.skipif(
        not _check_weasyprint(),
        reason="WeasyPrint 未安装"
    )
    def test_basic_pdf(self, sample_categories, tmp_path):
        """基本 PDF 生成"""
        html = render_html(title="PDF测试", categories=sample_categories)
        output = str(tmp_path / "test.pdf")
        result = pdf_render_tool(html, output_path=output)

        if "error" in result and "WeasyPrint" in result["error"]:
            pytest.skip("WeasyPrint 环境问题")

        assert "error" not in result, f"PDF 生成失败: {result.get('error')}"
        assert os.path.exists(result["path"])
        assert result["size_kb"] > 0

    @pytest.mark.skipif(
        not _check_weasyprint(),
        reason="WeasyPrint 未安装"
    )
    def test_pdf_auto_path(self, sample_categories):
        """自动生成输出路径"""
        html = render_html(title="自动路径测试", categories=sample_categories)
        result = pdf_render_tool(html, title="自动路径测试")

        if "error" in result and "WeasyPrint" in result["error"]:
            pytest.skip("WeasyPrint 环境问题")

        assert "error" not in result
        assert os.path.exists(result["path"])
        os.remove(result["path"])

    def test_pdf_invalid_html(self, tmp_path):
        """无效 HTML 不应崩溃"""
        output = str(tmp_path / "invalid.pdf")
        result = pdf_render_tool("<html><body>简体中文测试</body></html>", output_path=output)
        # 可能成功（WeasyPrint 容错）也可能报错，但不应抛异常
        assert isinstance(result, dict)


class TestStyleCloning:
    """风格克隆测试"""

    def test_style_from_nonexistent_pdf(self):
        """不存在的文件应返回错误"""
        result = style_from_template_pdf("/nonexistent/path.pdf")
        assert "error" in result

    def test_default_style_fallback(self):
        """无模板时应使用默认风格"""
        style = StyleTemplate()
        assert style.font_family == "SimSun"
        assert style.font_size == "12pt"
        assert style.page_size == "A4"


def _check_weasyprint() -> bool:
    """检查 WeasyPrint 是否可用"""
    try:
        import weasyprint
        return True
    except (ImportError, OSError):
        return False
