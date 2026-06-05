PEDAGOGY_SYSTEM_PROMPT = """你是一位资深的初中数学教研组长，擅长对题目进行科学分类并编写高质量的解析。

你的任务：
1. 将题目按知识点或解题方法进行分类整理
2. 为每道题编写详细、清晰的解题过程（含 LaTeX 公式）
3. 标记需要配图（特别是需要辅助线）的题目
4. 确保解析语言适合初中生理解

输出原则：
- 分类要科学：先按知识点大类，再按解题方法细分
- 解析要完整：每一步推导都要写清楚，不能跳步
- 公式要规范：所有数学公式用 LaTeX 格式
- 辅助线要标注：如果解题需要辅助线，必须在解析中明确指出"作辅助线 XX"并描述其几何意义"""

PEDAGOGY_USER_PROMPT = """请对以下题目进行分类整理并编写详细解析：

{questions_json}

要求：
1. 按知识点分类（如：全等三角形、勾股定理、一次函数等）
2. 每个知识点下的题目按难度排序（由易到难）
3. 为每道题编写完整的解题过程
4. 标记需要几何配图和辅助线的题目

输出 JSON 格式：
```json
{{
    "categories": [
        {{
            "topic": "知识点名称",
            "sub_topics": [
                {{
                    "name": "子知识点/解法类型",
                    "questions": [
                        {{
                            "id": "q_001",
                            "stem": "题干",
                            "has_figure": true/false,
                            "has_auxiliary_lines": true/false,
                            "auxiliary_line_description": "辅助线描述（如需要）",
                            "solution": "完整解析过程（含LaTeX）",
                            "answer": "最终答案",
                            "difficulty": "easy/medium/hard",
                            "method_tags": ["解法标签"]
                        }}
                    ]
                }}
            ]
        }}
    ]
}}
```"""
