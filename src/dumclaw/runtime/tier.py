"""
Dumclaw v2 - Model Tier Detection
Auto-detect available models and recommend configuration
"""

import requests
import json
from dataclasses import dataclass
from typing import List, Optional, Dict
from enum import Enum

TIER_DUMCLAW = "dumclaw"      # <7B
TIER_DUMBCLAW = "dumbclaw"    # 7B-13B
TIER_DUMBCLAW_PRO = "dumbclaw_pro"  # Hybrid

OLLAMA_URL = "http://localhost:11434"

@dataclass
class ModelInfo:
    name: str
    size_gb: float
    context_length: int
    tier: str
    family: str
    can_embed: bool = False

@dataclass
class DetectionResult:
    inference_model: Optional[ModelInfo]
    embedding_model: Optional[ModelInfo]
    recommended_embedding_install: bool = False
    configuration: Dict[str, bool] = None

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
    
    def detect(self) -> DetectionResult:
        """Detect available models and return configuration recommendations."""
        models = self._list_models()
        
        inference_model = None
        embedding_model = None
        recommended_embedding_install = False
        
        # Find best inference model
        for model in models:
            if model.get("embedding"):
                embedding_model = self._create_model_info(model)
            elif inference_model is None or self._is_better_inference(model, inference_model):
                inference_model = self._create_model_info(model)
        
        # Check if embedding model is available
        if not embedding_model:
            # Check for common embedding model names
            for model in models:
                name = model.get("name", "").lower()
                if "embed" in name or "nomic" in name:
                    embedding_model = self._create_model_info(model)
                    break
        
        if not embedding_model:
            recommended_embedding_install = True
        
        # Determine configuration
        config = self._recommend_configuration(inference_model)
        
        return DetectionResult(
            inference_model=inference_model,
            embedding_model=embedding_model,
            recommended_embedding_install=recommended_embedding_install,
            configuration=config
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
        """Determine Dumclaw tier based on model size."""
        if size_gb < 7:
            return TIER_DUMCLAW
        elif size_gb < 14:
            return TIER_DUMBCLAW
        else:
            return TIER_DUMBCLAW_PRO
    
    def _is_better_inference(self, model: Dict, current: ModelInfo) -> bool:
        """Check if this model is better for inference than current."""
        current_size = current.size_gb
        new_size = model.get("size", 0) / (1024 ** 3)
        
        # Prefer models that can actually run well
        # For Dumclaw, smaller is often better (faster, less memory)
        # But we want at least 1B parameters
        
        # For inference, prefer models in the sweet spot
        # 1B-4B for Dumclaw, 7B-13B for Dumbclaw
        
        return new_size < current_size and new_size >= 0.5  # At least 0.5GB (1B model)
    
    def _recommend_configuration(self, model: Optional[ModelInfo]) -> Dict[str, bool]:
        """Recommend configuration based on detected model.
        
        Dumclaw tier system:
        - <7B: Dumclaw (multi-call, great for old hardware)
        - 7B-13B: Dumbclaw (smarter orchestration, better hardware)
        - Any + cloud: Dumbclaw Pro (hybrid local+cloud)
        
        Note: Any model can run in Dumclaw mode - tier is about
        optimization strategy, not model restriction.
        """
        if model is None:
            return {
                "multi_call_orchestration": True,
                "smart_embedding_triggers": False,
                "cloud_escalation_available": False,
                "requires_upgrade": True,
            }
        
        tier = model.tier
        
        return {
            "multi_call_orchestration": tier == TIER_DUMCLAW,
            "smart_embedding_triggers": tier in [TIER_DUMBCLAW, TIER_DUMBCLAW_PRO],
            "cloud_escalation_available": tier == TIER_DUMBCLAW_PRO,
            "requires_upgrade": False,
        }
    
    def format_detection_result(self, result: DetectionResult) -> str:
        """Format detection result for display."""
        lines = []
        lines.append("=== Model Detection Results ===\n")
        
        tier_descriptions = {
            "dumclaw": "Dumclaw - Multi-call mode (great for any hardware)",
            "dumbclaw": "Dumbclaw - Smarter orchestration (needs 7B+)",
            "dumbclaw_pro": "Dumbclaw Pro - Hybrid local+cloud",
        }
        
        if result.inference_model:
            model = result.inference_model
            lines.append(f"Inference Model:")
            lines.append(f"  Name: {model.name}")
            lines.append(f"  Size: {model.size_gb} GB")
            lines.append(f"  Context: {model.context_length}")
            lines.append(f"  Tier: {tier_descriptions.get(model.tier, model.tier)}")
            lines.append("")
        else:
            lines.append("Inference Model: Not detected")
            lines.append("")
        
        if result.embedding_model:
            lines.append(f"Embedding Model: {result.embedding_model.name}")
            lines.append(f"  Size: {result.embedding_model.size_gb} GB")
            lines.append("")
        elif result.recommended_embedding_install:
            lines.append("Embedding Model: Not installed (recommended for memory)")
            lines.append("  Run: ollama pull nomic-embed-text")
            lines.append("")
        
        config = result.configuration
        lines.append("Dumclaw Configuration:")
        lines.append(f"  Multi-call orchestration: {config.get('multi_call_orchestration')}")
        lines.append(f"  Smart embedding triggers: {config.get('smart_embedding_triggers')}")
        lines.append(f"  Cloud escalation: {config.get('cloud_escalation_available')}")
        
        if config.get("requires_upgrade"):
            lines.append("")
            lines.append("⚠️  No model detected. Install Ollama and pull a model:")
            lines.append("")
            lines.append("   # For old hardware (recommended starting point):")
            lines.append("   ollama pull granite4:1b")
            lines.append("")
            lines.append("   # For more capable hardware:")
            lines.append("   ollama pull llama3.2:7b")
            lines.append("")
            lines.append("   Note: Dumclaw works with any model - tier optimizes strategy")
        
        return "\n".join(lines)


def detect_models() -> DetectionResult:
    """Convenience function to detect models."""
    detector = ModelDetector()
    return detector.detect()


if __name__ == "__main__":
    print("Detecting Ollama models...\n")
    result = detect_models()
    print(ModelDetector().format_detection_result(result))
