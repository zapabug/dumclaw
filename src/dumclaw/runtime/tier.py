from dataclasses import dataclass
from enum import Enum


class ModelTier(Enum):
    REASONING = "reasoning"
    FAST = "fast"
    EMBEDDING = "embedding"
    UNKNOWN = "unknown"


@dataclass
class ModelInfo:
    name: str
    tier: ModelTier
    display_name: str


class ModelDetector:
    REASONING_MODELS = {
        "deepseek-r1", "r1", "qwen-qwq", "qwq",
        "o1", "o3", "o4", "claude-opus", "claude-sonnet",
    }
    FAST_MODELS = {
        "llama3", "llama3.1", "llama3.2", "llama3.3",
        "qwen2", "qwen2.5", "mistral", "gemma2", "phi",
    }
    EMBEDDING_MODELS = {"nomic-embed-text", "mxbai-embed-large", "embed"}

    def detect(self, model_name: str) -> ModelInfo:
        model_lower = model_name.lower()
        
        if any(m in model_lower for m in self.REASONING_MODELS):
            tier = ModelTier.REASONING
        elif any(m in model_lower for m in self.EMBEDDING_MODELS):
            tier = ModelTier.EMBEDDING
        elif any(m in model_lower for m in self.FAST_MODELS):
            tier = ModelTier.FAST
        else:
            tier = ModelTier.UNKNOWN
        
        return ModelInfo(
            name=model_name,
            tier=tier,
            display_name=self.format_detection_result(tier),
        )

    def format_detection_result(self, tier: ModelTier) -> str:
        return {
            ModelTier.REASONING: "Deep Thinker",
            ModelTier.FAST: "Quick Runner", 
            ModelTier.EMBEDDING: "Memory Keeper",
            ModelTier.UNKNOWN: "Flexible Worker",
        }[tier]
