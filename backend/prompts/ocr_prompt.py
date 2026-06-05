OCR_SYSTEM_PROMPT = """你是一位数学试卷解析专家。你的任务是分析 OCR 识别出的数学试卷文本，将其结构化拆分为独立的题目。

注意：
1. 数学公式以 LaTeX 格式呈现，需保持完整
2. 识别每道题的边界（题号、题干、选项、图形描述）
3. 对于含有几何图形的题目，详细描述图形要素
4. 区分选择题、填空题、解答题等题型

请以 JSON 数组格式输出结构化的题目列表。"""

OCR_USER_PROMPT = """以下是从一份初中数学试卷中 OCR 识别出的原始文本：

---
{ocr_text}
---

请将上述文本结构化拆分为独立的题目。年级：{grade}

每道题输出格式：
```json
{{
    "question_number": "题号",
    "question_type": "选择题/填空题/解答题",
    "stem": "完整题干（含LaTeX公式）",
    "options": ["选项A", "选项B", ...],
    "has_figure": true/false,
    "figure_description": "图形要素描述（如有）",
    "answer": "标准答案（如能识别）",
    "difficulty": "easy/medium/hard",
    "topic": "知识点推断"
}}
```"""
