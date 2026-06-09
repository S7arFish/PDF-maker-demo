"""
配置管理 API — 读取/更新 .env 文件中的 API Key 和参数
"""

import os
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/config", tags=["config"])

# .env 文件路径
ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"

# 所有可配置项及其在 .env 中的键名
CONFIG_KEYS = {
    "llm_provider": "LLM_PROVIDER",
    "llm_model": "LLM_MODEL",
    "llm_temperature": "LLM_TEMPERATURE",
    "llm_max_tokens": "LLM_MAX_TOKENS",
    "anthropic_api_key": "ANTHROPIC_API_KEY",
    "openai_api_key": "OPENAI_API_KEY",
    "deepseek_api_key": "DEEPSEEK_API_KEY",
    "google_api_key": "GOOGLE_API_KEY",
    "mimo_api_key": "MIMO_API_KEY",
    "custom_provider_name": "CUSTOM_PROVIDER_NAME",
    "custom_api_key": "CUSTOM_API_KEY",
    "custom_base_url": "CUSTOM_BASE_URL",
    "tavily_api_key": "TAVILY_API_KEY",
    "mathpix_app_id": "MATHPIX_APP_ID",
    "mathpix_app_key": "MATHPIX_APP_KEY",
    "host": "HOST",
    "port": "PORT",
}

# field name -> settings attribute 映射
FIELD_TO_ATTR = {k: k for k in CONFIG_KEYS}


class ConfigResponse(BaseModel):
    """配置状态响应"""
    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-4-20250514"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 4096
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    deepseek_api_key: str = ""
    google_api_key: str = ""
    mimo_api_key: str = ""
    custom_provider_name: str = ""
    custom_api_key: str = ""
    custom_base_url: str = ""
    tavily_api_key: str = ""
    mathpix_app_id: str = ""
    mathpix_app_key: str = ""
    host: str = "0.0.0.0"
    port: int = 8000


class ConfigUpdateRequest(BaseModel):
    """配置更新请求 — 只更新传入的字段"""
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_temperature: float | None = None
    llm_max_tokens: int | None = None
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    deepseek_api_key: str | None = None
    google_api_key: str | None = None
    mimo_api_key: str | None = None
    custom_provider_name: str | None = None
    custom_api_key: str | None = None
    custom_base_url: str | None = None
    tavily_api_key: str | None = None
    mathpix_app_id: str | None = None
    mathpix_app_key: str | None = None
    host: str | None = None
    port: int | None = None


def _mask_key(value: str) -> str:
    """脱敏显示 API Key：保留前6位和后4位"""
    if not value or len(value) <= 10:
        return "***已配置***" if value else ""
    return value[:6] + "..." + value[-4:]


def _read_env() -> dict[str, str]:
    """读取 .env 文件，返回键值对字典"""
    env = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                env[key.strip()] = value.strip()
    return env


def _write_env(env: dict[str, str]):
    """将字典写回 .env 文件，保留注释和格式"""
    lines = []
    existing_order = []

    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                lines.append(line)
                continue
            if "=" in stripped:
                key, _, _ = stripped.partition("=")
                key = key.strip()
                existing_order.append(key)
                value = env.get(key, "")
                lines.append(f"{key}={value}")

    # 追加新增的键
    for key, value in env.items():
        if key not in existing_order:
            lines.append(f"{key}={value}")

    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_response_from_env() -> ConfigResponse:
    """直接从 .env 文件构建响应（不依赖 settings 对象）"""
    env = _read_env()
    return ConfigResponse(
        llm_provider=env.get("LLM_PROVIDER", "anthropic"),
        llm_model=env.get("LLM_MODEL", "claude-sonnet-4-20250514"),
        llm_temperature=float(env.get("LLM_TEMPERATURE", "0.3")),
        llm_max_tokens=int(env.get("LLM_MAX_TOKENS", "4096")),
        anthropic_api_key=_mask_key(env.get("ANTHROPIC_API_KEY", "")),
        openai_api_key=_mask_key(env.get("OPENAI_API_KEY", "")),
        deepseek_api_key=_mask_key(env.get("DEEPSEEK_API_KEY", "")),
        google_api_key=_mask_key(env.get("GOOGLE_API_KEY", "")),
        mimo_api_key=_mask_key(env.get("MIMO_API_KEY", "")),
        custom_provider_name=env.get("CUSTOM_PROVIDER_NAME", ""),
        custom_api_key=_mask_key(env.get("CUSTOM_API_KEY", "")),
        custom_base_url=env.get("CUSTOM_BASE_URL", ""),
        tavily_api_key=_mask_key(env.get("TAVILY_API_KEY", "")),
        mathpix_app_id=_mask_key(env.get("MATHPIX_APP_ID", "")),
        mathpix_app_key=_mask_key(env.get("MATHPIX_APP_KEY", "")),
        host=env.get("HOST", "0.0.0.0"),
        port=int(env.get("PORT", "8000")),
    )


def _sync_settings(env: dict[str, str]):
    """将 .env 中的值同步到 settings 对象（内存）"""
    from config import settings

    type_map = {
        "llm_temperature": float,
        "llm_max_tokens": int,
        "port": int,
    }

    for field, env_key in CONFIG_KEYS.items():
        if env_key in env:
            value = env[env_key]
            # 类型转换
            converter = type_map.get(field, str)
            try:
                converted = converter(value) if value else (converter() if converter is not int else 0)
            except (ValueError, TypeError):
                converted = "" if converter is str else 0
            object.__setattr__(settings, field, converted)


@router.get("", response_model=ConfigResponse)
async def get_config():
    """获取当前配置状态（API Key 脱敏显示，直接读 .env）"""
    return _build_response_from_env()


@router.put("", response_model=ConfigUpdateRequest)
async def update_config(req: ConfigUpdateRequest):
    """更新配置（写入 .env 并同步到内存中的 settings）"""
    env = _read_env()

    # 只更新用户传入的非 None 字段
    updates = req.model_dump(exclude_none=True)
    for field, value in updates.items():
        env_key = CONFIG_KEYS.get(field)
        if env_key:
            env[env_key] = str(value)

    # 写入 .env
    if not ENV_PATH.exists():
        ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    _write_env(env)

    # 同步到内存中的 settings
    _sync_settings(env)

    # 返回更新后的配置（脱敏）
    return _build_response_from_env()
