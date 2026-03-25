"""
Dumclaw v2 - Embedding System
Creates and manages vector embeddings via Ollama.
"""

import requests
from typing import List, Optional

DEFAULT_EMBED_MODEL = "nomic-embed-text"


class Embedder:
    """
    Text embedding via Ollama.
    
    Creates vector embeddings for semantic similarity search.
    """
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = DEFAULT_EMBED_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._dimension: Optional[int] = None
    
    def embed(self, text: str) -> List[float]:
        """
        Create embedding for a single text.
        
        Args:
            text: Text to embed
            
        Returns:
            Vector embedding as list of floats
        """
        response = requests.post(
            f"{self.base_url}/api/embeddings",
            json={
                "model": self.model,
                "prompt": text
            },
            timeout=60
        )
        
        if response.status_code != 200:
            raise RuntimeError(f"Embedding failed: {response.status_code} - {response.text}")
        
        data = response.json()
        return data.get("embedding", [])
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Create embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of vector embeddings
        """
        embeddings = []
        for text in texts:
            try:
                emb = self.embed(text)
                embeddings.append(emb)
            except Exception as e:
                print(f"Warning: Failed to embed text: {e}")
                embeddings.append(None)
        
        return embeddings
    
    def is_available(self) -> bool:
        """Check if Ollama is available."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def list_models(self) -> List[str]:
        """List available embedding models."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m.get("name", "") for m in models if "embed" in m.get("name", "").lower()]
        except:
            pass
        return []
    
    @property
    def dimension(self) -> Optional[int]:
        """Get embedding dimension (cached after first call)."""
        if self._dimension is None:
            try:
                emb = self.embed("dimension check")
                self._dimension = len(emb)
            except:
                pass
        return self._dimension


def get_embedder(model: str = DEFAULT_EMBED_MODEL) -> Embedder:
    """Get default embedder instance."""
    return Embedder(model=model)
