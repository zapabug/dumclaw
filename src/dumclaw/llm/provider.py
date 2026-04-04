"""
LLM Provider Detection and Model Recommendation.

Detects available LLM providers and recommends models based on system resources.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum


class Provider(Enum):
    OLLAMA = "ollama"
    LMSTUDIO = "lmstudio"
    LLAMACPP = "llamacpp"
    NONE = "none"


@dataclass
class SystemInfo:
    ram_gb: float
    vram_gb: float
    cpu_cores: int
    os: str


@dataclass
class ModelRecommendation:
    name: str
    size: str
    min_ram_gb: float
    description: str
    recommended: bool


def get_system_info() -> SystemInfo:
    """Get system resource information."""
    import psutil

    ram = psutil.virtual_memory()
    ram_gb = ram.total / (1024**3)

    vram_gb = check_nvidia_smi()
    if vram_gb == 0:
        vram_gb = check_amd_smi()

    import platform

    os_name = platform.system().lower()

    return SystemInfo(
        ram_gb=round(ram_gb, 1),
        vram_gb=round(vram_gb, 1),
        cpu_cores=psutil.cpu_count(logical=False) or 4,
        os=os_name,
    )


def check_nvidia_smi() -> float:
    """Check NVIDIA GPU VRAM using nvidia-smi or pynvml."""
    # Try pynvml first (works without sudo in most cases)
    try:
        import pynvml

        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        vram_gb = info.total / (1024**3)
        pynvml.nvmlShutdown()
        return round(vram_gb, 1)
    except Exception:
        pass

    # Fallback to nvidia-smi
    import shutil

    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        for path in ["/usr/bin/nvidia-smi", "/usr/local/bin/nvidia-smi"]:
            if os.path.exists(path):
                nvidia_smi = path
                break

    if not nvidia_smi:
        return 0.0

    try:
        result = subprocess.run(
            [nvidia_smi, "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            vram_mb = float(result.stdout.strip().split("\n")[0])
            return vram_mb / 1024
    except Exception:
        pass
    return 0.0


def check_amd_smi() -> float:
    """Check AMD GPU VRAM using rocm-smi."""
    try:
        result = subprocess.run(
            ["rocm-smi", "--showmeminfo", "vram", "--json"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            import json

            data = json.loads(result.stdout)
            # Parse AMD output format
            for device in data.get("card", []):
                for key, _value in device.items():
                    if "VRAM" in key and "Used" not in key:
                        # Try to extract GB value
                        pass
    except Exception:
        pass
    return 0.0


def check_provider(provider: Provider) -> bool:
    """Check if a provider is available."""
    if provider == Provider.OLLAMA:
        return check_ollama()
    elif provider == Provider.LMSTUDIO:
        return check_lmstudio()
    elif provider == Provider.LLAMACPP:
        return shutil.which("llama-cli") is not None
    return False


def check_ollama() -> bool:
    """Check if Ollama CLI is available."""
    if shutil.which("ollama") is None:
        return False
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_lmstudio() -> bool:
    """Check if LM Studio is running."""
    try:
        import requests

        resp = requests.get("http://localhost:1234/v1/models", timeout=2)
        return resp.status_code == 200
    except Exception:
        return False


def detect_available_providers() -> list[Provider]:
    """Detect all available LLM providers."""
    available: list[Provider] = []
    for provider in Provider:
        if provider != Provider.NONE and check_provider(provider):
            available.append(provider)
    return available


def recommend_models(system: SystemInfo) -> list[ModelRecommendation]:
    """
    Recommend models based on system resources.

    Returns models appropriate for the system's RAM/VRAM.
    """
    recommendations = []

    if system.vram_gb >= 24:
        recommendations.extend(
            [
                ModelRecommendation(
                    name="llama3.3:70b",
                    size="70B",
                    min_ram_gb=48,
                    description="Best quality, needs lots of RAM",
                    recommended=True,
                ),
                ModelRecommendation(
                    name="qwen2.5:72b",
                    size="72B",
                    min_ram_gb=48,
                    description="Excellent reasoning, bilingual",
                    recommended=False,
                ),
            ]
        )

    if system.ram_gb >= 16 or system.vram_gb >= 8:
        recommendations.extend(
            [
                ModelRecommendation(
                    name="llama3.2:3b",
                    size="3B",
                    min_ram_gb=6,
                    description="Fast, good for general tasks",
                    recommended=True,
                ),
                ModelRecommendation(
                    name="qwen2.5:7b",
                    size="7B",
                    min_ram_gb=8,
                    description="Balanced performance",
                    recommended=True,
                ),
                ModelRecommendation(
                    name="mistral-nemo:12b",
                    size="12B",
                    min_ram_gb=14,
                    description="Strong reasoning",
                    recommended=False,
                ),
            ]
        )

    if system.ram_gb >= 8:
        recommendations.extend(
            [
                ModelRecommendation(
                    name="phi3.5:3.8b",
                    size="3.8B",
                    min_ram_gb=4,
                    description="Fast, Microsoft model",
                    recommended=True,
                ),
                ModelRecommendation(
                    name="granite4:2b",
                    size="2B",
                    min_ram_gb=4,
                    description="IBM, efficient",
                    recommended=False,
                ),
            ]
        )

    if system.ram_gb >= 4:
        recommendations.append(
            ModelRecommendation(
                name="llama3.2:1b",
                size="1B",
                min_ram_gb=2,
                description="Minimal requirements, basic tasks",
                recommended=True,
            )
        )

    return recommendations


def install_ollama_sdk() -> bool:
    """Install Ollama Python SDK."""
    try:
        result = subprocess.run(
            ["pip", "install", "ollama"],
            capture_output=True,
            timeout=60,
        )
        return result.returncode == 0
    except Exception:
        return False
