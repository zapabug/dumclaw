"""Dumclaw LLM Module."""

from dumclaw.llm.ollama import OllamaClient
from dumclaw.llm.provider import (
    detect_available_providers,
    recommend_models,
    get_system_info,
    check_ollama,
    check_nvidia_smi,
    install_ollama_sdk,
    Provider,
    SystemInfo,
    ModelRecommendation,
)

__all__ = [
    "OllamaClient",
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
