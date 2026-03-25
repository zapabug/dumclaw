"""
Dumclaw v2 - Skills Manifest Schema
Enhanced CVMI-compatible manifest for Skills v2
"""

import json
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum

class ManifestVersion(Enum):
    V1 = "1.0"
    V2 = "2.0"

class SkillCategory(Enum):
    GENERAL = "general"
    CODE = "code"
    SYSTEM = "system"
    NETWORK = "network"
    DATA = "data"
    AI = "ai"
    SECURITY = "security"
    AUTOMATION = "automation"
    PRODUCTIVITY = "productivity"
    COMMUNICATION = "communication"
    UTILITY = "utility"

class TierRequirement(Enum):
    """Dumclaw tier requirements for skills."""
    MINIMAL = "minimal"      # 500M-1B models
    AGENT = "agent"          # 9B-20B models
    PRO = "pro"             # Any model + cloud
    ANY = "any"             # Works on all tiers

    @property
    def max_skills(self) -> int:
        """Maximum number of skills for this tier."""
        return {
            "minimal": 6,
            "agent": 5,
            "pro": float("inf"),
            "any": 6,
        }.get(self.value, 6)


class ExecutionMode(Enum):
    """How the skill uses the LLM."""
    DIRECT_EXECUTE = "direct_execute"  # Skill does the work, LLM just formats
    LLM_ONLY = "llm_only"            # LLM handles everything
    HYBRID = "hybrid"                 # LLM + skill collaboration


class ModelSize(Enum):
    """Required model size for the skill."""
    TINY_500M = "500m"
    SMALL_1B = "1b"
    MEDIUM_3B = "3b"
    MEDIUM_9B = "9b"
    LARGE_20B = "20b"
    ANY = "any"


class SkillSource(Enum):
    """Where the skill came from."""
    LOCAL = "local"
    CLAWHUB = "clawhub"
    CVMI = "cvmi"
    OTHER = "other"

@dataclass
class Parameter:
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None
    enum_values: List[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)

@dataclass
class Action:
    name: str
    description: str
    parameters: List[Parameter] = field(default_factory=list)
    returns: str = "void"

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": [p.to_dict() for p in self.parameters],
            "returns": self.returns
        }

@dataclass
class Dependency:
    name: str
    version: str
    optional: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)

@dataclass
class Resource:
    name: str
    path: str
    description: str
    type: str = "file"

    def to_dict(self) -> Dict:
        return asdict(self)

@dataclass
class SkillManifest:
    """
    Enhanced CVMI-compatible skill manifest (v2.0).
    
    Key changes for Dumclaw v2.2:
    - Skill name = user trigger phrase (post, dm, weather, etc.)
    - Triggers field for intent + expression matching
    - Execution mode (direct_execute for minimal tier)
    - Tier-based skill loading
    - Source tracking (clawhub, cvmi, local)
    
    Full schema reference:
    - name: Unique skill identifier (MUST be user trigger phrase)
    - version: Semantic version (x.y.z)
    - description: Short description (<200 chars)
    - triggers: List of trigger phrases for matching
    - execution: Execution mode (direct_execute/llm_only/hybrid)
    - tier: Required tier (minimal/agent/pro/any)
    - min_model: Minimum model size required
    - source: Where skill came from (clawhub/cvmi/local)
    - actions: Available actions with parameters
    - dependencies: Required dependencies
    - resources: Bundled resources
    - env_vars: Required environment variables
    - config_schema: Configuration schema
    - examples: Usage examples
    """
    
    version_manifest: str = "2.0"
    name: str = ""
    version: str = "1.0.0"
    description: str = ""
    long_description: str = ""
    
    author_name: str = ""
    author_npub: str = ""
    homepage: str = ""
    repository: str = ""
    
    category: str = "general"
    source: str = "local"
    
    triggers: List[str] = field(default_factory=list)
    execution: str = "direct_execute"
    tier: str = "any"
    min_model: str = "any"
    
    entrypoint: str = "execute.py"
    language: str = "python"
    
    actions: List[Action] = field(default_factory=list)
    dependencies: List[Dependency] = field(default_factory=list)
    resources: List[Resource] = field(default_factory=list)
    
    env_vars: Dict[str, str] = field(default_factory=dict)
    config_schema: Dict = field(default_factory=dict)
    
    examples: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    
    price_sats: int = 0
    license: str = "MIT"
    
    created_at: str = ""
    updated_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.updated_at:
            self.updated_at = self.created_at
    
    def validate(self) -> List[str]:
        """Validate manifest and return list of errors."""
        errors = []
        
        if not self.name:
            errors.append("name is required")
        elif not self.name.replace("-", "").replace("_", "").isalnum():
            errors.append("name must be alphanumeric with dashes/underscores")
        
        if not self.version:
            errors.append("version is required")
        
        if len(self.description) > 200:
            errors.append("description must be <200 characters")
        
        if self.category not in [c.value for c in SkillCategory]:
            errors.append(f"invalid category: {self.category}")
        
        if self.tier not in [t.value for t in TierRequirement]:
            errors.append(f"invalid tier: {self.tier}")
        
        if self.execution not in [e.value for e in ExecutionMode]:
            errors.append(f"invalid execution mode: {self.execution}")
        
        if self.min_model != "any" and self.min_model not in [m.value for m in ModelSize]:
            errors.append(f"invalid min_model: {self.min_model}")
        
        if self.source not in [s.value for s in SkillSource]:
            errors.append(f"invalid source: {self.source}")
        
        if not self.triggers:
            errors.append("triggers are recommended for intent matching")
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if manifest is valid."""
        return len(self.validate()) == 0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "version": self.version_manifest,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "long_description": self.long_description,
            "author": {
                "name": self.author_name,
                "npub": self.author_npub,
            },
            "homepage": self.homepage,
            "repository": self.repository,
            "category": self.category,
            "source": self.source,
            "triggers": self.triggers,
            "execution": self.execution,
            "tier": self.tier,
            "min_model": self.min_model,
            "entrypoint": self.entrypoint,
            "language": self.language,
            "actions": [a.to_dict() for a in self.actions],
            "dependencies": [d.to_dict() for d in self.dependencies],
            "resources": [r.to_dict() for r in self.resources],
            "env_vars": self.env_vars,
            "config_schema": self.config_schema,
            "examples": self.examples,
            "tags": self.tags,
            "price_sats": self.price_sats,
            "license": self.license,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
    
    def to_json(self, indent: int = 2) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "SkillManifest":
        """Create from dictionary."""
        author = data.get("author", {})
        
        actions = [
            Action(
                name=a["name"],
                description=a["description"],
                parameters=[Parameter(**p) for p in a.get("parameters", [])],
                returns=a.get("returns", "void")
            )
            for a in data.get("actions", [])
        ]
        
        dependencies = [
            Dependency(**d)
            for d in data.get("dependencies", [])
        ]
        
        resources = [
            Resource(**r)
            for r in data.get("resources", [])
        ]
        
        return cls(
            version_manifest=data.get("version", "2.0"),
            name=data.get("name", ""),
            version=data.get("version", "1.0.0"),
            description=data.get("description", ""),
            long_description=data.get("long_description", ""),
            author_name=author.get("name", ""),
            author_npub=author.get("npub", ""),
            homepage=data.get("homepage", ""),
            repository=data.get("repository", ""),
            category=data.get("category", "general"),
            source=data.get("source", "local"),
            triggers=data.get("triggers", []),
            execution=data.get("execution", "direct_execute"),
            tier=data.get("tier", "any"),
            min_model=data.get("min_model", "any"),
            entrypoint=data.get("entrypoint", "execute.py"),
            language=data.get("language", "python"),
            actions=actions,
            dependencies=dependencies,
            resources=resources,
            env_vars=data.get("env_vars", {}),
            config_schema=data.get("config_schema", {}),
            examples=data.get("examples", []),
            tags=data.get("tags", []),
            price_sats=data.get("price_sats", 0),
            license=data.get("license", "MIT"),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> "SkillManifest":
        """Create from JSON string."""
        return cls.from_dict(json.loads(json_str))
    
    @classmethod
    def from_file(cls, path: Path) -> "SkillManifest":
        """Load manifest from file."""
        with open(path) as f:
            return cls.from_dict(json.load(f))
    
    def save(self, path: Path):
        """Save manifest to file."""
        with open(path, "w") as f:
            f.write(self.to_json())


def create_manifest(
    name: str,
    description: str,
    category: str = "general",
    version: str = "1.0.0",
    **kwargs
) -> SkillManifest:
    """Helper to create a new skill manifest."""
    return SkillManifest(
        name=name,
        description=description,
        category=category,
        version=version,
        **kwargs
    )


def validate_manifest(path: Path) -> Dict[str, Any]:
    """Validate a manifest file."""
    try:
        manifest = SkillManifest.from_file(path)
        errors = manifest.validate()
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "manifest": manifest.to_dict()
        }
    except Exception as e:
        return {
            "valid": False,
            "errors": [str(e)],
            "manifest": None
        }
