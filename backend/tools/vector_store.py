"""
本地 RAG 向量库工具 — 基于 ChromaDB
支持题库的导入、检索、管理
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any, Optional

import chromadb
from sentence_transformers import SentenceTransformer

from config import settings

# 全局 embedding 模型（首次加载较慢，后续复用）
_embedding_model: Optional[SentenceTransformer] = None
_chroma_client: Optional[Any] = None


def _get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    return _embedding_model


def _get_collection() -> chromadb.Collection:
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=settings.vector_dir)
    return _chroma_client.get_or_create_collection(
        name=settings.chroma_collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def _generate_id(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


def add_questions_to_db(questions: list[dict], source_name: str = "") -> dict[str, Any]:
    """
    将题目列表导入向量库

    Args:
        questions: 题目字典列表，需包含 stem 字段
        source_name: 来源试卷名称

    Returns:
        {"added": int, "duplicates": int}
    """
    collection = _get_collection()
    model = _get_embedding_model()

    documents = []
    ids = []
    metadatas = []

    for q in questions:
        stem = q.get("stem", "")
        if not stem:
            continue

        doc_id = _generate_id(stem)
        doc_text = f"{stem} {q.get('topic', '')} {q.get('answer', '')}"

        documents.append(doc_text)
        ids.append(doc_id)
        metadatas.append({
            "source": source_name,
            "topic": q.get("topic", ""),
            "difficulty": q.get("difficulty", "medium"),
            "question_type": q.get("question_type", ""),
            "stem": stem[:500],  # 元数据中保留前500字符
        })

    if not documents:
        return {"added": 0, "duplicates": 0}

    embeddings = model.encode(documents).tolist()

    # 检查已有 ID 去重
    existing = set()
    try:
        existing_result = collection.get(ids=ids)
        existing = set(existing_result["ids"])
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("向量库去重检查失败: %s", e)

    new_docs, new_ids, new_embs, new_metas = [], [], [], []
    for i, doc_id in enumerate(ids):
        if doc_id not in existing:
            new_docs.append(documents[i])
            new_ids.append(doc_id)
            new_embs.append(embeddings[i])
            new_metas.append(metadatas[i])

    if new_docs:
        collection.add(
            documents=new_docs,
            embeddings=new_embs,
            ids=new_ids,
            metadatas=new_metas,
        )

    return {"added": len(new_docs), "duplicates": len(ids) - len(new_docs)}


def vector_store_tool(
    query: str,
    n_results: int = 5,
    topic_filter: str | None = None,
    difficulty_filter: str | None = None,
) -> list[dict[str, Any]]:
    """
    从本地向量库检索相似题目

    Args:
        query: 检索查询（知识点/题目描述）
        n_results: 返回结果数量
        topic_filter: 知识点过滤
        difficulty_filter: 难度过滤

    Returns:
        相似题目列表
    """
    collection = _get_collection()
    model = _get_embedding_model()

    query_embedding = model.encode([query]).tolist()

    where_filter = {}
    if topic_filter and difficulty_filter:
        where_filter = {
            "$and": [
                {"topic": {"$eq": topic_filter}},
                {"difficulty": {"$eq": difficulty_filter}},
            ]
        }
    elif topic_filter:
        where_filter = {"topic": {"$eq": topic_filter}}
    elif difficulty_filter:
        where_filter = {"difficulty": {"$eq": difficulty_filter}}

    try:
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
            where=where_filter if where_filter else None,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        return [{"error": f"向量检索失败: {str(e)}"}]

    items = []
    if results and results["ids"] and results["ids"][0]:
        for i in range(len(results["ids"][0])):
            items.append({
                "id": results["ids"][0][i],
                "content": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "similarity": 1 - results["distances"][0][i],  # cosine distance → similarity
            })

    return items
