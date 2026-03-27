"""
Dumclaw v2 - Intent Parser
Structured output parsing for intent classification
"""

import json
import re
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from dumclaw.llm import OllamaClient, GenerationRequest

class IntentType(Enum):
    UNKNOWN = "unknown"
    GREETING = "greeting"
    QUESTION = "question"
    TASK = "task"
    COMMAND = "command"
    WORKAROUND_REQUEST = "workaround_request"
    WORKAROUND_SHARE = "workaround_share"
    STATUS_CHECK = "status_check"
    HELP = "help"
    FEEDBACK = "feedback"

@dataclass
class IntentEntity:
    type: str
    value: str
    confidence: float = 1.0

@dataclass
class ParsedIntent:
    intent: IntentType
    confidence: float
    entities: List[IntentEntity] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    raw_query: str = ""
    suggested_actions: List[str] = field(default_factory=list)
    context_needed: List[str] = field(default_factory=list)
    parsed_at: datetime = field(default_factory=datetime.now)

class IntentClassifier:
    """Classifies user intent from natural language."""
    
    SYSTEM_PROMPT = """Classify the user's intent. Respond with JSON only:

{
  "intent": "question|task|command|greeting|workaround_request|workaround_share|status_check|help|feedback|unknown",
  "confidence": 0.0-1.0,
  "parameters": {"key": "value"},
  "entities": [{"type": "person|tool|topic|action", "value": "extracted value"}],
  "suggested_actions": ["action1", "action2"],
  "context_needed": ["memory", "tool_name"]
}

Intent definitions:
- greeting: Hello, hi, hey, etc.
- question: Asking for information
- task: Requesting something be done
- command: Direct command like "search", "show", "run"
- workaround_request: Asking for a solution/fix
- workaround_share: Sharing a solution discovered
- status_check: Asking about status
- help: Requesting assistance
- feedback: Providing feedback or criticism"""

    def __init__(self, llm_client: OllamaClient, model: str):
        self.llm = llm_client
        self.model = model
    
    def classify(self, query: str) -> ParsedIntent:
        """Classify user query into intent."""
        quick_match = self._quick_classify(query)
        if quick_match.confidence > 0.9:
            return quick_match
        
        return self._llm_classify(query)
    
    def _quick_classify(self, query: str) -> ParsedIntent:
        """Fast heuristics-based classification."""
        query_lower = query.lower().strip()
        
        greeting_patterns = ["hello", "hi", "hey", "greetings", "good morning", "good afternoon", "good evening"]
        if any(query_lower.startswith(p) for p in greeting_patterns):
            return ParsedIntent(
                intent=IntentType.GREETING,
                confidence=1.0,
                raw_query=query
            )
        
        question_patterns = ["what", "how", "why", "when", "where", "who", "which", "?"]
        if any(query_lower.startswith(p) for p in question_patterns):
            return ParsedIntent(
                intent=IntentType.QUESTION,
                confidence=0.7,
                raw_query=query
            )
        
        command_patterns = ["search", "show", "list", "run", "execute", "do", "start", "stop", "check"]
        if any(query_lower.startswith(p) for p in command_patterns):
            return ParsedIntent(
                intent=IntentType.COMMAND,
                confidence=0.8,
                raw_query=query
            )
        
        workaround_request_patterns = ["fix", "workaround", "solution", "problem", "issue", "bug", "error", "doesn't work", "not working"]
        if any(p in query_lower for p in workaround_request_patterns):
            return ParsedIntent(
                intent=IntentType.WORKAROUND_REQUEST,
                confidence=0.7,
                raw_query=query
            )
        
        workaround_share_patterns = ["i fixed", "solution:", "here's how", "workaround:", "i solved", "found a fix"]
        if any(p in query_lower for p in workaround_share_patterns):
            return ParsedIntent(
                intent=IntentType.WORKAROUND_SHARE,
                confidence=0.8,
                raw_query=query
            )
        
        status_patterns = ["status", "how are you", "are you there", "you okay"]
        if any(p in query_lower for p in status_patterns):
            return ParsedIntent(
                intent=IntentType.STATUS_CHECK,
                confidence=0.8,
                raw_query=query
            )
        
        help_patterns = ["help", "assist", "support", "can you", "could you"]
        if any(p in query_lower for p in help_patterns):
            return ParsedIntent(
                intent=IntentType.HELP,
                confidence=0.7,
                raw_query=query
            )
        
        return ParsedIntent(
            intent=IntentType.UNKNOWN,
            confidence=0.3,
            raw_query=query
        )
    
    def _llm_classify(self, query: str) -> ParsedIntent:
        """Use LLM for classification."""
        request = GenerationRequest(
            model=self.model,
            prompt=f"{self.SYSTEM_PROMPT}\n\nUser input: {query}",
            temperature=0.1,
            max_tokens=256,
            stream=False
        )
        
        try:
            response = self.llm.generate(request)
            data = json.loads(response.response)
            
            intent_str = data.get("intent", "unknown")
            intent = IntentType(intent_str) if intent_str in [e.value for e in IntentType] else IntentType.UNKNOWN
            
            entities = [
                IntentEntity(type=e["type"], value=e["value"])
                for e in data.get("entities", [])
            ]
            
            return ParsedIntent(
                intent=intent,
                confidence=data.get("confidence", 0.5),
                entities=entities,
                parameters=data.get("parameters", {}),
                raw_query=query,
                suggested_actions=data.get("suggested_actions", []),
                context_needed=data.get("context_needed", [])
            )
        except (json.JSONDecodeError, ValueError):
            return ParsedIntent(
                intent=IntentType.UNKNOWN,
                confidence=0.3,
                raw_query=query
            )

class ParameterExtractor:
    """Extracts structured parameters from unstructured input."""
    
    @staticmethod
    def extract_email(text: str) -> Optional[str]:
        pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        match = re.search(pattern, text)
        return match.group(0) if match else None
    
    @staticmethod
    def extract_npub(text: str) -> Optional[str]:
        pattern = r'npub1[a-z0-9]{57}'
        match = re.search(pattern, text.lower())
        return match.group(0) if match else None
    
    @staticmethod
    def extract_naddr(text: str) -> Optional[str]:
        pattern = r'naddr1[a-z0-9]{59,}'
        match = re.search(pattern, text.lower())
        return match.group(0) if match else None
    
    @staticmethod
    def extract_number(text: str) -> Optional[float]:
        pattern = r'-?\d+\.?\d*'
        match = re.search(pattern, text)
        return float(match.group(0)) if match else None
    
    @staticmethod
    def extract_urls(text: str) -> List[str]:
        pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        return re.findall(pattern, text)
    
    @staticmethod
    def extract_quoted_strings(text: str) -> List[str]:
        pattern = r'"([^"]*)"'
        return re.findall(pattern, text)
    
    @classmethod
    def extract_all(cls, text: str) -> Dict[str, Any]:
        """Extract all common parameter types."""
        return {
            "email": cls.extract_email(text),
            "npub": cls.extract_npub(text),
            "naddr": cls.extract_naddr(text),
            "number": cls.extract_number(text),
            "urls": cls.extract_urls(text),
            "quoted_strings": cls.extract_quoted_strings(text),
        }

class IntentParser:
    """
    Main intent parsing system.
    Combines classification and parameter extraction.
    """
    
    def __init__(
        self,
        llm_client: Optional[OllamaClient] = None,
        model: Optional[str] = None
    ):
        self.llm = llm_client or OllamaClient()
        
        from dumclaw.runtime.tier import ModelDetector
        detector = ModelDetector()
        detection = detector.detect()
        
        self.model = model or (detection.inference_model.name if detection.inference_model else "llama3.2:3b")
        
        self.classifier = IntentClassifier(self.llm, self.model)
        self.param_extractor = ParameterExtractor()
    
    def parse(self, query: str) -> ParsedIntent:
        """Parse user query into structured intent."""
        intent = self.classifier.classify(query)
        
        params = self.param_extractor.extract_all(query)
        params = {k: v for k, v in params.items() if v is not None}
        
        if params:
            if intent.parameters:
                intent.parameters.update(params)
            else:
                intent.parameters = params
        
        return intent
    
    def format_intent(self, intent: ParsedIntent) -> str:
        """Format intent for display/debugging."""
        lines = [
            f"Intent: {intent.intent.value}",
            f"Confidence: {intent.confidence:.0%}",
            f"Query: {intent.raw_query[:50]}...",
        ]
        
        if intent.entities:
            lines.append(f"Entities: {[e.value for e in intent.entities]}")
        
        if intent.parameters:
            lines.append(f"Parameters: {intent.parameters}")
        
        if intent.suggested_actions:
            lines.append(f"Actions: {intent.suggested_actions}")
        
        return "\n".join(lines)

def parse_intent(query: str) -> ParsedIntent:
    """Convenience function to parse intent."""
    parser = IntentParser()
    return parser.parse(query)
