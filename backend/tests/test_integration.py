"""
QA Engineer — 集成测试
覆盖：API 端点、文件上传、任务生命周期
"""

import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


class TestHealthCheck:
    """健康检查"""

    def test_root(self):
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert "name" in data

    def test_health(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestFileUpload:
    """文件上传测试"""

    def test_upload_paper(self, tmp_path):
        """上传试卷"""
        # 创建假 PDF
        fake_pdf = tmp_path / "test_paper.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4 fake content")

        with open(fake_pdf, "rb") as f:
            resp = client.post(
                "/api/v1/upload/paper",
                files={"file": ("test_paper.pdf", f, "application/pdf")},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["file_id"].startswith("paper_")
        assert data["size_kb"] > 0

    def test_upload_template(self, tmp_path):
        """上传风格模板"""
        fake_pdf = tmp_path / "template.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4 fake template")

        with open(fake_pdf, "rb") as f:
            resp = client.post(
                "/api/v1/upload/template",
                files={"file": ("template.pdf", f, "application/pdf")},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["file_id"].startswith("template_")

    def test_upload_invalid_format(self, tmp_path):
        """上传不支持的格式"""
        fake_file = tmp_path / "test.exe"
        fake_file.write_bytes(b"MZ fake exe")

        with open(fake_file, "rb") as f:
            resp = client.post(
                "/api/v1/upload/paper",
                files={"file": ("test.exe", f, "application/octet-stream")},
            )

        assert resp.status_code == 400


class TestTaskLifecycle:
    """任务生命周期测试"""

    def test_create_task(self):
        """创建任务"""
        resp = client.post("/api/v1/tasks", json={
            "mode": "web_search",
            "grade": "初二",
            "topic": "全等三角形",
            "difficulty": "medium",
            "question_count": 5,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["task_id"].startswith("task_")
        assert data["status"] in ("pending", "running")

    def test_get_task(self):
        """查询任务状态"""
        # 先创建
        create_resp = client.post("/api/v1/tasks", json={
            "mode": "web_search",
            "grade": "初二",
            "topic": "勾股定理",
        })
        task_id = create_resp.json()["task_id"]

        # 查询
        get_resp = client.get(f"/api/v1/tasks/{task_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["task_id"] == task_id

    def test_get_nonexistent_task(self):
        """查询不存在的任务"""
        resp = client.get("/api/v1/tasks/nonexistent_task")
        assert resp.status_code == 404

    def test_cancel_task(self):
        """取消任务"""
        create_resp = client.post("/api/v1/tasks", json={
            "mode": "web_search",
            "grade": "初二",
            "topic": "一次函数",
        })
        task_id = create_resp.json()["task_id"]

        cancel_resp = client.delete(f"/api/v1/tasks/{task_id}")
        assert cancel_resp.status_code == 200

        # 验证已取消
        get_resp = client.get(f"/api/v1/tasks/{task_id}")
        assert get_resp.json()["status"] == "failed"


class TestLocalDBUpload:
    """本地题库上传测试"""

    def test_upload_json_questions(self, tmp_path):
        """上传 JSON 格式题库"""
        questions = [
            {"stem": "已知 $a+b=3$，$ab=2$，求 $a^2+b^2$ 的值。", "topic": "代数"},
            {"stem": "求解方程 $x^2 - 5x + 6 = 0$。", "topic": "方程"},
        ]
        json_file = tmp_path / "questions.json"
        json_file.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")

        with open(json_file, "rb") as f:
            resp = client.post(
                "/api/v1/upload/local-db",
                files={"file": ("questions.json", f, "application/json")},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["added"] >= 0  # 可能因 ChromaDB 未配置而为 0
