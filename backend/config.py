"""
全局配置 — 通过 .env 文件加载 API Keys 和路径
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings


# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # === LLM 提供商 ===
    llm_provider: str = "anthropic"  # anthropic / openai / deepseek / ollama / google / mimo
    llm_model: str = "claude-sonnet-4-20250514"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 4096

    # === 各厂商 API Key ===
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    deepseek_api_key: str = ""
    google_api_key: str = ""
    mimo_api_key: str = ""

    # === 自定义提供商（OpenAI 兼容） ===
    custom_provider_name: str = ""
    custom_api_key: str = ""
    custom_base_url: str = ""

    # === Mathpix OCR ===
    mathpix_app_id: str = ""
    mathpix_app_key: str = ""

    # === Tavily Search ===
    tavily_api_key: str = ""

    # === 路径 ===
    upload_dir: str = str(BASE_DIR / "data" / "uploads")
    template_dir: str = str(BASE_DIR / "data" / "templates")
    output_dir: str = str(BASE_DIR / "data" / "output")
    vector_dir: str = str(BASE_DIR / "data" / "vectors")

    # === ChromaDB ===
    chroma_collection_name: str = "math_questions"

    # === Server ===
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    model_config = {"env_file": str(BASE_DIR / ".env"), "env_file_encoding": "utf-8"}


settings = Settings()

# 确保目录存在
for d in [settings.upload_dir, settings.template_dir, settings.output_dir, settings.vector_dir]:
    os.makedirs(d, exist_ok=True)


# 各 provider 需要的 API Key（避免循环导入）
_PROVIDER_KEYS = {
    "anthropic": ["anthropic_api_key"],
    "openai": ["openai_api_key"],
    "deepseek": ["deepseek_api_key"],
    "ollama": [],
    "google": ["google_api_key"],
    "mimo": ["mimo_api_key"],
}


def check_required_keys():
    """启动时校验必要 API Key 是否配置，缺失时打印警告（不阻塞启动）"""
    import logging
    logger = logging.getLogger(__name__)
    warnings = []

    provider = settings.llm_provider.lower()

    # 检查当前 provider 需要的 key
    required_keys = _PROVIDER_KEYS.get(provider, [])
    key_fields = {
        "anthropic_api_key": settings.anthropic_api_key,
        "openai_api_key": settings.openai_api_key,
        "deepseek_api_key": settings.deepseek_api_key,
        "google_api_key": settings.google_api_key,
        "mimo_api_key": settings.mimo_api_key,
    }
    for key_name in required_keys:
        if not key_fields.get(key_name):
            warnings.append(f"{key_name.upper()} — 当前 provider [{provider}] 需要此 Key")

    if not settings.mathpix_app_id or not settings.mathpix_app_key:
        warnings.append("MATHPIX_APP_ID / MATHPIX_APP_KEY — OCR 功能不可用")
    if not settings.tavily_api_key:
        warnings.append("TAVILY_API_KEY — 联网搜索功能不可用")
    for w in warnings:
        logger.warning("⚠️ 未配置: %s", w)
    return warnings


check_required_keys()
