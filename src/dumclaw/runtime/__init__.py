"""
Dumclaw v2 - Runtime Layer
Agent runtime with orchestration, intent parsing, and persona management
"""

from .agent import (
    DumclawAgent,
    start_agent,
    stop_agent,
    show_status,
)

from .orchestrator import (
    Orchestrator,
    OrchestratorConfig,
    ExecutionPlan,
    TaskStep,
    StepRegistry,
    create_orchestrator,
)

from .intent_parser import (
    IntentParser,
    IntentType,
    ParsedIntent,
    IntentEntity,
    IntentClassifier,
    ParameterExtractor,
    parse_intent,
)

from .persona import (
    PersonaManager,
    Persona,
    PersonaType,
    PersonaTraits,
    get_persona_manager,
    create_custom_persona,
)

from .validator import (
    ToolValidator,
    ActionValidator,
    ResponseSanitizer,
    ActionRegistry,
    ValidationResult,
    ValidationError,
    ValidationLevel,
    create_validator,
)

from .tier import (
    ModelDetector,
    ModelInfo,
    DetectionResult,
    TierConfig,
    detect_models,
    get_tier_for_model,
    TIER_MINIMAL,
    TIER_AGENT,
    TIER_PRO,
    TIER_CONFIGS,
)

__all__ = [
    # Agent
    "DumclawAgent",
    "start_agent",
    "stop_agent",
    "show_status",
    
    # Orchestrator
    "Orchestrator",
    "OrchestratorConfig",
    "ExecutionPlan",
    "TaskStep",
    "StepRegistry",
    "create_orchestrator",
    
    # Intent
    "IntentParser",
    "IntentType",
    "ParsedIntent",
    "IntentEntity",
    "IntentClassifier",
    "ParameterExtractor",
    "parse_intent",
    
    # Persona
    "PersonaManager",
    "Persona",
    "PersonaType",
    "PersonaTraits",
    "get_persona_manager",
    "create_custom_persona",
    
    # Validator
    "ToolValidator",
    "ActionValidator",
    "ResponseSanitizer",
    "ActionRegistry",
    "ValidationResult",
    "ValidationError",
    "ValidationLevel",
    "create_validator",
    
    # Tier
    "ModelDetector",
    "ModelInfo",
    "DetectionResult",
    "TierConfig",
    "detect_models",
    "get_tier_for_model",
    "TIER_MINIMAL",
    "TIER_AGENT",
    "TIER_PRO",
    "TIER_CONFIGS",
]
