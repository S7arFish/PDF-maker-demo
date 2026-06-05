"""
QA Engineer — 测试运行脚本
支持选择性运行和覆盖率报告
"""

import subprocess
import sys


def run_all():
    """运行所有测试"""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(__file__).replace("run_tests.py", ""),
         "-v", "--tb=short", "-x"],
        cwd=str(__file__).rsplit("/", 1)[0] if "/" in __file__ else ".",
    )
    return result.returncode


def run_geometry():
    """仅运行几何绘图测试"""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "test_geometry.py", "-v", "--tb=short"],
    )
    return result.returncode


def run_pdf():
    """仅运行 PDF 渲染测试"""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "test_pdf_renderer.py", "-v", "--tb=short"],
    )
    return result.returncode


def run_agents():
    """仅运行 Agent 测试"""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "test_agents.py", "-v", "--tb=short"],
    )
    return result.returncode


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="运行测试套件")
    parser.add_argument("suite", nargs="?", default="all",
                        choices=["all", "geometry", "pdf", "agents", "integration"],
                        help="要运行的测试套件")
    args = parser.parse_args()

    if args.suite == "all":
        sys.exit(run_all())
    elif args.suite == "geometry":
        sys.exit(run_geometry())
    elif args.suite == "pdf":
        sys.exit(run_pdf())
    elif args.suite == "agents":
        sys.exit(run_agents())
    else:
        sys.exit(run_all())
