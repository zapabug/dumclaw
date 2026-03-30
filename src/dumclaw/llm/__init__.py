"""Dumclaw LLM Module."""

from dumclaw.llm.custom import CustomLLMClient
from dumclaw.llm.ollama import OllamaClient
from dumclaw.llm.provider import (
    ModelRecommendation,
    Provider,
    SystemInfo,
    check_nvidia_smi,
    check_ollama,
    detect_available_providers,
    get_system_info,
    install_ollama_sdk,
    recommend_models,
)

__all__ = [
    "OllamaClient",
    "CustomLLMClient",
    "detect_available_providers",
    "recommend_models",
    "get_system_info",
    "check_ollama",
    "check_nvidia_smi",
    "install_ollama_sdk",
    "Provider",
    "SystemInfo",
    "ModelRecommendation",
]
