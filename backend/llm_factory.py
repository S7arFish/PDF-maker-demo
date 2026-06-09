"""
LLM 工厂 — 根据配置返回对应的 LLM 实例
支持: Anthropic, OpenAI, DeepSeek, Ollama, Google Gemini, 小米 MiMo
"""

import asyncio
import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from config import settings

logger = logging.getLogger(__name__)


class EmptyLLMResponse(Exception):
    """LLM 返回了空内容（部分不稳定 provider 偶发，如 mimo）"""


async def ainvoke_with_retry(
    llm: BaseChatModel,
    messages: list[BaseMessage],
    *,
    timeout: float = 120,
    retries: int = 3,
    retry_on_timeout: bool = False,
    require_nonempty: bool = True,
):
    """
    带重试的 LLM 异步调用，专门应对慢/不稳定 provider（如 mimo 免费版）：

    - 返回空内容：快速重试（这类失败几乎是瞬时返回的，重试代价极低、收益高）
    - 偶发异常（网络抖动、限流等）：重试
    - 超时：默认不重试（避免把长等待翻倍），可用 retry_on_timeout=True 开启

    重试耗尽后抛出最后一次的异常，交由调用方处理（降级/跳过）。

    Args:
        llm: LLM 实例
        messages: 消息列表
        timeout: 单次调用超时（秒）
        retries: 最大尝试次数
        retry_on_timeout: 是否对超时也重试
        require_nonempty: 是否要求非空内容（空则视为失败并重试）

    Returns:
        LLM 响应对象（response.content 非空）
    """
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = await asyncio.wait_for(llm.ainvoke(messages), timeout=timeout)
            content = (resp.content or "").strip() if isinstance(resp.content, str) else resp.content
            if require_nonempty and not content:
                raise EmptyLLMResponse("LLM 返回空内容")
            if attempt > 1:
                logger.info("LLM 调用在第 %d 次尝试成功", attempt)
            return resp
        except asyncio.TimeoutError as e:
            last_err = e
            if not retry_on_timeout:
                raise
            logger.warning("LLM 调用超时（第 %d/%d 次），重试中...", attempt, retries)
        except Exception as e:  # noqa: BLE001 — 包含 EmptyLLMResponse 与网络/限流异常
            last_err = e
            logger.warning("LLM 调用失败（第 %d/%d 次）：%s，重试中...", attempt, retries, type(e).__name__)

        if attempt < retries:
            await asyncio.sleep(min(1.5 * attempt, 5))  # 轻量退避

    assert last_err is not None
    raise last_err


def create_llm(
    temperature: float = 0.3,
    max_tokens: int = 4096,
) -> BaseChatModel:
    """
    根据 settings.llm_provider 创建对应的 LLM 实例

    Args:
        temperature: 温度参数
        max_tokens: 最大输出 token 数

    Returns:
        LangChain BaseChatModel 实例
    """
    provider = settings.llm_provider.lower()

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif provider == "deepseek":
        # DeepSeek 兼容 OpenAI 接口
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.deepseek_api_key,
            base_url="https://api.deepseek.com/v1",
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=settings.llm_model,
            temperature=temperature,
            num_predict=max_tokens,
        )

    elif provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=settings.google_api_key,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    elif provider == "mimo":
        # 小米 MiMo 兼容 OpenAI 接口
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.mimo_api_key,
            base_url="https://token-plan-cn.xiaomimimo.com/v1",
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif provider == "custom":
        # 自定义提供商，兼容 OpenAI 接口（适合第三方/中转站）
        from langchain_openai import ChatOpenAI
        if not settings.custom_base_url:
            raise ValueError("自定义提供商需要在设置中配置 API Base URL")
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.custom_api_key or "sk-custom",
            base_url=settings.custom_base_url,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    else:
        raise ValueError(
            f"不支持的 LLM 提供商: {provider}。"
            f"支持的提供商: anthropic, openai, deepseek, ollama, google, mimo, custom"
        )


# 各 provider 的默认模型名称
DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-4-20250514",
    "openai": "gpt-4o",
    "deepseek": "deepseek-chat",
    "ollama": "qwen2.5:14b",
    "google": "gemini-2.0-flash",
    "mimo": "mimo-v2.5-pro",
    "custom": "",
}

# 各 provider 需要的 API Key 配置名
PROVIDER_KEYS = {
    "anthropic": ["anthropic_api_key"],
    "openai": ["openai_api_key"],
    "deepseek": ["deepseek_api_key"],
    "ollama": [],  # 本地运行，不需要 key
    "google": ["google_api_key"],
    "mimo": ["mimo_api_key"],
    "custom": ["custom_api_key"],
}

# provider 的中文显示名
PROVIDER_NAMES = {
    "anthropic": "Anthropic (Claude)",
    "openai": "OpenAI (GPT)",
    "deepseek": "DeepSeek",
    "ollama": "Ollama (本地模型)",
    "google": "Google (Gemini)",
    "mimo": "小米 (MiMo)",
    "custom": "自定义提供商",
}
