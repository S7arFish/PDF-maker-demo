"""
联网搜索工具 — 基于 Tavily Search API
"""

import json
from typing import Any

from tavily import TavilyClient
from config import settings


def web_search_tool(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """
    联网搜索初中数学真题/模拟题

    Args:
        query: 搜索关键词，如 "初二 全等三角形 中考真题"
        max_results: 最大返回结果数

    Returns:
        搜索结果列表，每项包含 title, url, content
    """
    if not settings.tavily_api_key:
        return [{"error": "Tavily API key 未配置"}]

    try:
        client = TavilyClient(api_key=settings.tavily_api_key)
        response = client.search(
            query=query,
            max_results=max_results,
            search_depth="advanced",
            include_answer=True,
        )

        results = []
        for item in response.get("results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
            })

        # 附加 Tavily 的总结答案
        if response.get("answer"):
            results.insert(0, {
                "title": "搜索摘要",
                "url": "",
                "content": response["answer"],
            })

        return results

    except Exception as e:
        return [{"error": f"搜索失败: {str(e)}"}]


def format_search_results(results: list[dict]) -> str:
    """格式化搜索结果为可读文本"""
    if not results:
        return "未找到相关结果。"
    if "error" in results[0]:
        return f"搜索出错: {results[0]['error']}"

    formatted = []
    for i, r in enumerate(results, 1):
        formatted.append(f"### 结果 {i}: {r['title']}\n来源: {r['url']}\n{r['content']}\n")
    return "\n---\n".join(formatted)
