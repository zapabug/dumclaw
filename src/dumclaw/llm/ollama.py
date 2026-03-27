"""
Dumclaw v2 - Ollama LLM Client
Handles inference and embedding generation via Ollama API
"""

import requests
import json
import struct
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

OLLAMA_URL = "http://localhost:11434"

class ModelFamily(Enum):
    LLAMA = "llama"
    MISTRAL = "mistral"
    QWEN = "qwen"
    PHI = "phi"
    GRANITE = "granite"
    NOMIC = "nomic"
    UNKNOWN = "unknown"

@dataclass
class GenerationRequest:
    model: str
    prompt: str
    system: Optional[str] = None
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 40
    max_tokens: int = 512
    stop: Optional[List[str]] = None
    stream: bool = False

@dataclass
class GenerationResponse:
    model: str
    response: str
    done: bool
    context: Optional[List[int]] = None
    total_duration: Optional[int] = None
    load_duration: Optional[int] = None
    prompt_eval_count: Optional[int] = None
    eval_count: Optional[int] = None

@dataclass
class EmbeddingRequest:
    model: str
    text: str

@dataclass
class EmbeddingResponse:
    model: str
    embedding: List[float]
    dimension: int

class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_URL, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
    
    def _post(self, endpoint: str, data: Dict) -> requests.Response:
        return requests.post(
            f"{self.base_url}{endpoint}",
            json=data,
            timeout=self.timeout
        )
    
    def generate(self, request: GenerationRequest) -> GenerationResponse:
        """Generate text completion."""
        payload = {
            "model": request.model,
            "prompt": request.prompt,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "top_k": request.top_k,
            "options": {
                "num_predict": request.max_tokens,
            },
            "stream": request.stream,
        }
        
        if request.system:
            payload["system"] = request.system
        if request.stop:
            payload["stop"] = request.stop
        
        response = self._post("/api/generate", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama generate failed: {response.status_code} - {response.text}")
        
        data = response.json()
        
        return GenerationResponse(
            model=data.get("model", request.model),
            response=data.get("response", ""),
            done=data.get("done", True),
            context=data.get("context"),
            total_duration=data.get("total_duration"),
            load_duration=data.get("load_duration"),
            prompt_eval_count=data.get("prompt_eval_count"),
            eval_count=data.get("eval_count"),
        )
    
    def generate_structured(
        self,
        model: str,
        prompt: str,
        schema: Dict[str, Any],
        system: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate structured JSON output matching a schema."""
        schema_str = json.dumps(schema)
        
        payload = {
            "model": model,
            "prompt": prompt,
            "format": schema,
            "temperature": 0.1,
            "options": {
                "num_predict": 512,
            },
            "stream": False,
        }
        
        if system:
            payload["system"] = system
        
        response = self._post("/api/generate", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama structured generate failed: {response.status_code}")
        
        data = response.json()
        response_text = data.get("response", "")
        
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response_text[start:end])
            raise ValueError(f"Could not parse JSON from response: {response_text[:200]}")
    
    def chat(self, model: str, messages: List[Dict[str, str]], **kwargs) -> Dict:
        """Send chat messages and get a response."""
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            **kwargs
        }
        
        response = self._post("/api/chat", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama chat failed: {response.status_code} - {response.text}")
        
        return response.json()
    
    def create_embedding(self, request: EmbeddingRequest) -> EmbeddingResponse:
        """Create an embedding for text."""
        payload = {
            "model": request.model,
            "prompt": request.text,
        }
        
        response = self._post("/api/embeddings", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama embedding failed: {response.status_code} - {response.text}")
        
        data = response.json()
        embedding = data.get("embedding", [])
        
        return EmbeddingResponse(
            model=data.get("model", request.model),
            embedding=embedding,
            dimension=len(embedding),
        )
    
    def create_embeddings(self, model: str, texts: List[str]) -> List[EmbeddingResponse]:
        """Create embeddings for multiple texts."""
        responses = []
        for text in texts:
            try:
                resp = self.create_embedding(EmbeddingRequest(model=model, text=text))
                responses.append(resp)
            except Exception as e:
                print(f"Warning: Failed to embed text: {e}")
                responses.append(None)
        return responses
    
    def list_models(self) -> List[Dict]:
        """List available models."""
        response = requests.get(f"{self.base_url}/api/tags", timeout=5)
        if response.status_code == 200:
            return response.json().get("models", [])
        return []
    
    def is_model_available(self, model: str) -> bool:
        """Check if a model is available."""
        models = self.list_models()
        for m in models:
            if m.get("name") == model:
                return True
        return False
    
    def pull_model(self, model: str, insecure: bool = False) -> Dict:
        """Pull a model from Ollama registry."""
        payload = {"name": model}
        if insecure:
            payload["insecure"] = True
        
        response = self._post("/api/pull", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama pull failed: {response.status_code}")
        
        return response.json()
    
    def get_model_info(self, model: str) -> Dict:
        """Get information about a specific model."""
        payload = {"name": model}
        response = self._post("/api/show", payload)
        
        if response.status_code != 200:
            raise RuntimeError(f"Ollama show failed: {response.status_code}")
        
        return response.json()
    
    def detect_embedding_model(self) -> Optional[str]:
        """Auto-detect best embedding model."""
        models = self.list_models()
        
        candidates = ["nomic-embed-text", "mxbai-embed-large"]
        
        for candidate in candidates:
            for model in models:
                name = model.get("name", "").lower()
                if candidate in name:
                    return model.get("name")
        
        for model in models:
            name = model.get("name", "").lower()
            if "embed" in name:
                return model.get("name")
        
        return None
    
    def chat_with_tools(
        self,
        model: str,
        messages: List[Dict],
        tools: List[Dict],
        max_turns: int = 5
    ) -> Dict:
        """
        Chat with tool calling support.
        
        Args:
            model: Model name
            messages: Chat messages
            tools: Tool definitions in Ollama format
            max_turns: Maximum tool call iterations
            
        Returns:
            Final response after tool calls
        """
        from dumclaw.tools import execute_tool
        
        for turn in range(max_turns):
            payload = {
                "model": model,
                "messages": messages,
                "tools": tools,
                "stream": False,
            }
            
            response = self._post("/api/chat", payload)
            
            if response.status_code != 200:
                raise RuntimeError(f"Ollama chat failed: {response.status_code}")
            
            data = response.json()
            assistant_message = data.get("message", {})
            
            # Add assistant message to history
            messages.append(assistant_message)
            
            # Check for tool calls
            tool_calls = assistant_message.get("tool_calls", [])
            
            if not tool_calls:
                # No more tool calls, return response
                return data
            
            # Execute each tool call
            for tool_call in tool_calls:
                func = tool_call.get("function", {})
                tool_name = func.get("name", "")
                arguments = func.get("arguments", {})
                
                print(f"  → Calling tool: {tool_name}")
                
                try:
                    result = execute_tool(tool_name, arguments)
                except Exception as e:
                    result = f"Error: {str(e)}"
                
                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": str(result)
                })
        
        # Max turns reached, return what we have
        return data


def get_client() -> OllamaClient:
    """Get default Ollama client instance."""
    return OllamaClient()
