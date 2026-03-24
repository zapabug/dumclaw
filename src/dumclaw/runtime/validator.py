"""
Dumclaw v2 - Tool/Action Validator
Validates tool calls and action parameters
"""

import re
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum

class ValidationLevel(Enum):
    NONE = "none"
    BASIC = "basic"
    STRICT = "strict"

@dataclass
class ValidationError:
    field: str
    message: str
    code: str

@dataclass
class ValidationResult:
    valid: bool
    errors: List[ValidationError] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
    
    def add_error(self, field: str, message: str, code: str):
        self.valid = False
        self.errors.append(ValidationError(field, message, code))

@dataclass
class ParameterSchema:
    name: str
    type: str
    description: str = ""
    required: bool = True
    default: Any = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    pattern: Optional[str] = None
    enum_values: Optional[List[str]] = None

class ToolValidator:
    """Validates tool schemas and parameters."""
    
    TYPE_VALIDATORS = {
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "float": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "array": lambda v: isinstance(v, list),
        "object": lambda v: isinstance(v, dict),
        "number": lambda v: isinstance(v, (int, float)),
    }
    
    def __init__(self, level: ValidationLevel = ValidationLevel.BASIC):
        self.level = level
        self._schema_cache: Dict[str, Dict] = {}
    
    def validate_parameters(
        self,
        params: Dict[str, Any],
        schema: Dict[str, Any]
    ) -> ValidationResult:
        """Validate parameters against a schema."""
        result = ValidationResult(valid=True)
        
        required_fields = schema.get("required", [])
        
        for field in required_fields:
            if field not in params:
                result.add_error(
                    field,
                    f"Required field '{field}' is missing",
                    "MISSING_REQUIRED"
                )
        
        field_schemas = schema.get("properties", {})
        
        for field, value in params.items():
            field_schema = field_schemas.get(field, {})
            field_errors = self._validate_field(field, value, field_schema)
            for err in field_errors:
                result.add_error(err[0], err[1], err[2])
        
        if self.level == ValidationLevel.STRICT:
            allowed_fields = set(field_schemas.keys())
            extra_fields = set(params.keys()) - allowed_fields
            if extra_fields:
                for field in extra_fields:
                    result.add_error(
                        field,
                        f"Unknown field '{field}'",
                        "UNKNOWN_FIELD"
                    )
        
        return result
    
    def _validate_field(
        self,
        field: str,
        value: Any,
        schema: Dict[str, Any]
    ) -> List[tuple]:
        """Validate a single field against its schema."""
        errors = []
        
        field_type = schema.get("type", "string")
        type_validator = self.TYPE_VALIDATORS.get(field_type)
        
        if type_validator and not type_validator(value):
            errors.append((
                field,
                f"Expected type '{field_type}', got '{type(value).__name__}'",
                "TYPE_MISMATCH"
            ))
            return errors
        
        if field_type in ["integer", "float", "number"]:
            if schema.get("min_value") is not None:
                if value < schema["min_value"]:
                    errors.append((
                        field,
                        f"Value {value} is less than minimum {schema['min_value']}",
                        "BELOW_MINIMUM"
                    ))
            
            if schema.get("max_value") is not None:
                if value > schema["max_value"]:
                    errors.append((
                        field,
                        f"Value {value} exceeds maximum {schema['max_value']}",
                        "ABOVE_MAXIMUM"
                    ))
        
        if field_type == "string":
            if schema.get("min_length") is not None:
                if len(value) < schema["min_length"]:
                    errors.append((
                        field,
                        f"String length {len(value)} is below minimum {schema['min_length']}",
                        "TOO_SHORT"
                    ))
            
            if schema.get("max_length") is not None:
                if len(value) > schema["max_length"]:
                    errors.append((
                        field,
                        f"String length {len(value)} exceeds maximum {schema['max_length']}",
                        "TOO_LONG"
                    ))
            
            if schema.get("pattern"):
                pattern = re.compile(schema["pattern"])
                if not pattern.match(value):
                    errors.append((
                        field,
                        f"String does not match pattern '{schema['pattern']}'",
                        "PATTERN_MISMATCH"
                    ))
            
            if schema.get("enum"):
                if value not in schema["enum"]:
                    errors.append((
                        field,
                        f"Value '{value}' not in allowed values: {schema['enum']}",
                        "INVALID_ENUM"
                    ))
        
        if field_type == "array":
            if schema.get("min_items") is not None:
                if len(value) < schema["min_items"]:
                    errors.append((
                        field,
                        f"Array has {len(value)} items, minimum is {schema['min_items']}",
                        "TOO_FEW_ITEMS"
                    ))
            
            if schema.get("max_items") is not None:
                if len(value) > schema["max_items"]:
                    errors.append((
                        field,
                        f"Array has {len(value)} items, maximum is {schema['max_items']}",
                        "TOO_MANY_ITEMS"
                    ))
        
        return errors
    
    def validate_schema(self, schema: Dict[str, Any]) -> ValidationResult:
        """Validate that a schema itself is well-formed."""
        result = ValidationResult(valid=True)
        
        if not isinstance(schema, dict):
            result.add_error("schema", "Schema must be an object", "INVALID_SCHEMA")
            return result
        
        if "type" not in schema:
            result.add_error("schema", "Schema missing 'type' field", "MISSING_TYPE")
        
        if schema.get("type") == "object":
            if "properties" not in schema:
                result.add_error("schema", "Object schema missing 'properties'", "MISSING_PROPERTIES")
        
        return result

class ActionValidator:
    """Validates actions and their execution context."""
    
    def __init__(self, validator: ToolValidator):
        self.tool_validator = validator
    
    def validate_action(
        self,
        action_name: str,
        params: Dict[str, Any],
        allowed_actions: List[str]
    ) -> ValidationResult:
        """Validate an action call."""
        result = ValidationResult(valid=True)
        
        if action_name not in allowed_actions:
            result.add_error(
                action_name,
                f"Action '{action_name}' is not allowed",
                "ACTION_NOT_ALLOWED"
            )
        
        return result
    
    def validate_permission(
        self,
        action: str,
        user_context: Dict[str, Any]
    ) -> ValidationResult:
        """Validate user has permission for action."""
        result = ValidationResult(valid=True)
        
        restricted_actions = user_context.get("restricted_actions", [])
        if action in restricted_actions:
            result.add_error(
                action,
                f"Action '{action}' requires elevated permissions",
                "PERMISSION_DENIED"
            )
        
        return result

class ResponseSanitizer:
    """Sanitizes responses before sending."""
    
    def __init__(self):
        self._npubs_pattern = re.compile(r'npub1[a-z0-9]{57}')
        self._nsecs_pattern = re.compile(r'nsec1[a-z0-9]{57}')
        self._naddrs_pattern = re.compile(r'naddr1[a-z0-9]{59,}')
        self._keys_pattern = re.compile(r'\b(0x)?[0-9a-fA-F]{64}\b')
    
    def sanitize(self, text: str, level: str = "strict") -> str:
        """Sanitize text to prevent information leakage."""
        if level == "none":
            return text
        
        text = self._npubs_pattern.sub('[npub:REDACTED]', text)
        text = self._nsecs_pattern.sub('[nsec:REDACTED]', text)
        text = self._naddrs_pattern.sub('[naddr:REDACTED]', text)
        
        if level == "strict":
            text = self._keys_pattern.sub('[key:REDACTED]', text)
        
        return text
    
    def check_privacy(self, text: str) -> List[str]:
        """Check for potential privacy violations in text."""
        violations = []
        
        if self._npubs_pattern.search(text):
            violations.append("Contains npubs")
        if self._nsecs_pattern.search(text):
            violations.append("Contains nsecs")
        if self._naddrs_pattern.search(text):
            violations.append("Contains naddrs")
        
        return violations

class ActionRegistry:
    """Registry of valid actions with schemas."""
    
    def __init__(self):
        self._actions: Dict[str, Dict] = {}
    
    def register(self, name: str, schema: Dict, handler: Optional[Callable] = None):
        """Register an action with its schema."""
        self._actions[name] = {
            "schema": schema,
            "handler": handler,
            "name": name,
        }
    
    def get_schema(self, name: str) -> Optional[Dict]:
        """Get schema for an action."""
        action = self._actions.get(name)
        return action["schema"] if action else None
    
    def get_handler(self, name: str) -> Optional[Callable]:
        """Get handler for an action."""
        action = self._actions.get(name)
        return action["handler"] if action else None
    
    def list_actions(self) -> List[str]:
        """List all registered actions."""
        return list(self._actions.keys())
    
    def get_all_schemas(self) -> Dict[str, Dict]:
        """Get schemas for all actions."""
        return {name: self._actions[name]["schema"] for name in self._actions}

def create_validator(level: str = "basic") -> ToolValidator:
    """Create a validator with specified level."""
    level_map = {
        "none": ValidationLevel.NONE,
        "basic": ValidationLevel.BASIC,
        "strict": ValidationLevel.STRICT,
    }
    return ToolValidator(level_map.get(level, ValidationLevel.BASIC))
