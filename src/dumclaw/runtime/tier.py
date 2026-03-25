"""
Dumclaw v2 - Model Tier Detection
Auto-detect available models and recommend Dumclaw tier

Updated for v2.2:
- MINIMAL: 500M-1B (direct execute, LLM = communicator)
- AGENT: 9B-20B (semi-auto, limited skills)
- PRO: Any + cloud hybrid
"""

import requests
import json
from dataclasses import dataclass, field
from typing import List, Optional, Dict
from enum import Enum

TIER_MINIMAL = "minimal"      # 500M-1B
TIER_AGENT = "agent"          # 9B-20B
TIER_PRO = "pro"             # Any + cloud

OLLAMA_URL = "http://localhost:11434"

@dataclass
class ModelInfo:
    name: str
    size_gb: float
    context_length: int
    tier: str
    family: str
    can_embed: bool = False
    parameters_b: Optional[float] = None

@dataclass
class TierConfig:
    name: str
    min_model_gb: float
    max_model_gb: float
    max_skills: int
    can_cloud: bool
    llm_role: str
    description: str

TIER_CONFIGS = {
    TIER_MINIMAL: TierConfig(
        name=TIER_MINIMAL,
        min_model_gb=0.5,
        max_model_gb=3.0,
        max_skills=6,
        can_cloud=False,
        llm_role="communicator",
        description="Direct execute only. LLM formats output."
    ),
    TIER_AGENT: TierConfig(
        name=TIER_AGENT,
        min_model_gb=9.0,
        max_model_gb=25.0,
        max_skills=5,
        can_cloud=True,
        llm_role="orchestrator",
        description="Semi-autonomous. 9B with limited skills, 20B full."
    ),
    TIER_PRO: TierConfig(
        name=TIER_PRO,
        min_model_gb=0.0,
        max_model_gb=float("inf"),
        max_skills=float("inf"),
        can_cloud=True,
        llm_role="hybrid",
        description="Local + cloud. Privacy shield active."
    ),
}

@dataclass
class DetectionResult:
    inference_model: Optional[ModelInfo] = None
    embedding_model: Optional[ModelInfo] = None
    recommended_embedding_install: bool = False
    tier: str = TIER_MINIMAL
    tier_config: Optional[TierConfig] = None
    max_skills: int = 6
    warnings: List[str] = field(default_factory=list)

class ModelDetector:
    """Detect available Ollama models and determine Dumclaw tier."""
    
    # Known model families and their base sizes
    MODEL_FAMILIES = {
        "llama": {"base_size_gb": 3.5, "context": 4096},
        "llama3": {"base_size_gb": 4.7, "context": 8192},
        "llama3.2": {"base_size_gb": 2.0, "context": 8192},
        "phi": {"base_size_gb": 1.4, "context": 2048},
        "phi3": {"base_size_gb": 2.2, "context": 4096},
        "mistral": {"base_size_gb": 4.1, "context": 4096},
        "mixtral": {"base_size_gb": 26.0, "context": 4096},
        "qwen": {"base_size_gb": 4.5, "context": 4096},
        "qwen2": {"base_size_gb": 4.4, "context": 8192},
        "granite": {"base_size_gb": 0.7, "context": 8192},
        "granite4": {"base_size_gb": 0.7, "context": 8192},
        "codellama": {"base_size_gb": 3.8, "context": 4096},
        "codegemma": {"base_size_gb": 2.5, "context": 2048},
        "wizardcoder": {"base_size_gb": 3.8, "context": 4096},
        "nomic": {"base_size_gb": 0.03, "context": 8192, "embedding": True},
    }
    
    def __init__(self, ollama_url: str = OLLAMA_URL):
        self.ollama_url = ollama_url
    
    def detect(self, config_override: Optional[str] = None) -> DetectionResult:
        """Detect available models and return tier configuration."""
        models = self._list_models()
        
        inference_model = None
        embedding_model = None
        recommended_embedding_install = False
        
        for model in models:
            if model.get("embedding"):
                embedding_model = self._create_model_info(model)
            elif inference_model is None or self._is_better_inference(model, inference_model):
                inference_model = self._create_model_info(model)
        
        if not embedding_model:
            for model in models:
                name = model.get("name", "").lower()
                if "embed" in name or "nomic" in name:
                    embedding_model = self._create_model_info(model)
                    break
        
        if not embedding_model:
            recommended_embedding_install = True
        
        tier, tier_config, warnings = self._recommend_tier(inference_model, config_override)
        
        return DetectionResult(
            inference_model=inference_model,
            embedding_model=embedding_model,
            recommended_embedding_install=recommended_embedding_install,
            tier=tier,
            tier_config=tier_config,
            max_skills=tier_config.max_skills,
            warnings=warnings
        )
    
    def _list_models(self) -> List[Dict]:
        """List available Ollama models."""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                return response.json().get("models", [])
        except Exception:
            pass
        return []
    
    def _create_model_info(self, model: Dict) -> ModelInfo:
        """Create ModelInfo from Ollama model data."""
        name = model.get("name", "")
        size_bytes = model.get("size", 0)
        size_gb = size_bytes / (1024 ** 3)
        
        # Infer family from name
        family = "unknown"
        for fam, info in self.MODEL_FAMILIES.items():
            if fam in name.lower():
                family = fam
                break
        
        # Determine tier
        tier = self._determine_tier(size_gb)
        
        # Check if it's an embedding model
        can_embed = family in ["nomic"] or "embed" in name.lower()
        
        # Get context length (from family defaults if not in model)
        context_length = 4096
        if family in self.MODEL_FAMILIES:
            context_length = self.MODEL_FAMILIES[family].get("context", 4096)
        
        return ModelInfo(
            name=name,
            size_gb=round(size_gb, 2),
            context_length=context_length,
            tier=tier,
            family=family,
            can_embed=can_embed
        )
    
    def _determine_tier(self, size_gb: float) -> str:
        """Determine Dumclaw tier based on model size.
        
        Thresholds:
        - <3GB: MINIMAL (500M-1B, direct execute)
        - 3-25GB: AGENT (9B-20B, semi-auto)
        - Any + cloud: PRO
        """
        if size_gb < 3.0:
            return TIER_MINIMAL
        elif size_gb <= 25.0:
            return TIER_AGENT
        else:
            return TIER_PRO
    
    def _is_better_inference(self, model: Dict, current: ModelInfo) -> bool:
        """Check if this model is better for inference than current."""
        current_size = current.size_gb
        new_size = model.get("size", 0) / (1024 ** 3)
        
        # Prefer models that can actually run well
        # For Dumclaw MINIMAL, smaller is better (faster, less memory)
        # But we want at least 0.5GB (1B model)
        
        return new_size < current_size and new_size >= 0.5
    
    def _get_tier_config(self, tier: str) -> TierConfig:
        """Get tier configuration."""
        return TIER_CONFIGS.get(tier, TIER_CONFIGS[TIER_MINIMAL])
    
    def _recommend_tier(self, model: Optional[ModelInfo], config_override: Optional[str] = None) -> tuple[str, TierConfig, List[str]]:
        """Recommend tier and return config.
        
        Returns: (tier_name, tier_config, warnings)
        """
        warnings = []
        
        if config_override and config_override in TIER_CONFIGS:
            tier = config_override
            config = TIER_CONFIGS[tier]
            if model:
                warnings.append(f"Override: Using {tier} tier despite {model.size_gb}GB model")
            return tier, config, warnings
        
        if model is None:
            return TIER_MINIMAL, TIER_CONFIGS[TIER_MINIMAL], ["No model detected"]
        
        tier = model.tier
        config = self._get_tier_config(tier)
        
        if tier == TIER_AGENT and model.size_gb < 9.0:
            warnings.append(
                f"Agent tier recommended for 9B+, but model is {model.size_gb:.1f}GB. "
                "Consider using MINIMAL tier for better performance."
            )
        elif tier == TIER_MINIMAL and model.size_gb >= 9.0:
            warnings.append(
                f"Model is {model.size_gb:.1f}GB. Consider upgrading to AGENT tier "
                "for semi-autonomous capabilities."
            )
        
        return tier, config, warnings
    
    def format_detection_result(self, result: DetectionResult) -> str:
        """Format detection result for display."""
        lines = []
        lines.append("=== Dumclaw Model Detection ===\n")
        
        tier_descriptions = {
            TIER_MINIMAL: "MINIMAL - Direct execute, LLM as communicator",
            TIER_AGENT: "AGENT - Semi-auto, 3-5 skills (9B+ or 20B full)",
            TIER_PRO: "PRO - Local + cloud hybrid",
        }
        
        if result.inference_model:
            model = result.inference_model
            lines.append(f"Inference Model: {model.name}")
            lines.append(f"  Size: {model.size_gb:.1f} GB")
            lines.append(f"  Context: {model.context_length}")
            lines.append(f"  Tier: {tier_descriptions.get(model.tier, model.tier)}")
            lines.append("")
        else:
            lines.append("Inference Model: Not detected")
            lines.append("")
        
        if result.embedding_model:
            lines.append(f"Embedding Model: {result.embedding_model.name}")
            lines.append(f"  Size: {result.embedding_model.size_gb:.1f} GB")
            lines.append("")
        elif result.recommended_embedding_install:
            lines.append("Embedding Model: Not installed (recommended for memory)")
            lines.append("  Run: ollama pull nomic-embed-text")
            lines.append("")
        
        lines.append(f"Active Tier: {tier_descriptions.get(result.tier, result.tier)}")
        lines.append(f"Max Skills: {result.max_skills}")
        lines.append("")
        
        if result.warnings:
            lines.append("Warnings:")
            for warning in result.warnings:
                lines.append(f"  ⚠️  {warning}")
            lines.append("")
        
        if not result.inference_model:
            lines.append("Install Ollama and pull a model:")
            lines.append("")
            lines.append("  # For MINIMAL tier (old hardware):")
            lines.append("  ollama pull granite4:1b")
            lines.append("")
            lines.append("  # For AGENT tier (semi-auto):")
            lines.append("  ollama pull llama3.2:9b")
            lines.append("")
        
        return "\n".join(lines)


def detect_models(config_override: Optional[str] = None) -> DetectionResult:
    """Convenience function to detect models."""
    detector = ModelDetector()
    return detector.detect(config_override)


def get_tier_for_model(size_gb: float) -> str:
    """Get tier name for a given model size in GB."""
    if size_gb < 3.0:
        return TIER_MINIMAL
    elif size_gb <= 25.0:
        return TIER_AGENT
    else:
        return TIER_PRO


if __name__ == "__main__":
    import sys
    
    override = None
    if len(sys.argv) > 1:
        override = sys.argv[1]
        if override not in TIER_CONFIGS:
            print(f"Invalid tier: {override}")
            print(f"Valid tiers: {list(TIER_CONFIGS.keys())}")
            sys.exit(1)
    
    print("Detecting Ollama models...\n")
    result = detect_models(override)
    print(ModelDetector().format_detection_result(result))
