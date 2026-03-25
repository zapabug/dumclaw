"""
Dumclaw v2 - Skill Wrapper
Framework for skill configuration and admin-level cloud execution

The SkillWrapper is THE framework that:
1. Declares what each skill needs (requirements)
2. Tracks user-granted permissions
3. Stores cached data (contacts, etc.)
4. Checks if skill can execute
5. Gets missing requirements
6. Enables admin-level cloud delegation

Key principle: Tiny LLM never needs to know HOW to do things,
only WHAT the wrapper can provide.
"""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime

from dumclaw.skills.manifest import SkillManifest


class PermissionType(Enum):
    """What the skill can access."""
    CONTACTS = "contacts"           # Access to contact list
    NOSTR = "nostr"                # Nostr relay access
    PHONE = "phone"                # Phone/SMS access
    LOCATION = "location"          # GPS/location
    FILES = "files"               # File system access
    CLOUD = "cloud"               # Cloud LLM access
    MEMORY = "memory"             # Dumclaw memory access
    WALLET = "wallet"             # Ecash/wallet access
    NONE = "none"                 # No special permissions


class RequirementStatus(Enum):
    """Status of a requirement."""
    MET = "met"                    # Requirement satisfied
    MISSING = "missing"           # Not provided
    DENIED = "denied"             # User denied


@dataclass
class Requirement:
    """What a skill needs to function."""
    name: str                     # e.g., "user_npub", "contact_list"
    type: str                     # e.g., "npub", "list", "bool"
    description: str              # Human-readable description
    required: bool = True
    default: Any = None
    permission_needed: Optional[PermissionType] = None
    skill_needed: Optional[str] = None  # Another skill that provides this
    status: RequirementStatus = RequirementStatus.MISSING
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
            "default": self.default,
            "permission_needed": self.permission_needed.value if self.permission_needed else None,
            "skill_needed": self.skill_needed,
            "status": self.status.value,
        }


@dataclass
class Permission:
    """User-granted permission for a skill."""
    type: PermissionType
    granted: bool
    granted_at: str = ""
    scope: str = "full"           # "full", "read_only", "limited"
    
    def __post_init__(self):
        if not self.granted_at:
            self.granted_at = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        return {
            "type": self.type.value,
            "granted": self.granted,
            "granted_at": self.granted_at,
            "scope": self.scope,
        }


@dataclass
class SkillWrapper:
    """
    Wrapper around a skill that handles:
    - Requirements tracking
    - Permission management
    - Data caching
    - Execution readiness
    
    This is THE framework for admin-level cloud execution.
    """
    skill: SkillManifest
    requirements: List[Requirement] = field(default_factory=list)
    permissions: List[Permission] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    setup_complete: bool = False
    last_used: str = ""
    use_count: int = 0
    
    def __post_init__(self):
        # Load requirements from manifest if not provided
        if not self.requirements:
            self.requirements = self._extract_requirements()
    
    def _extract_requirements(self) -> List[Requirement]:
        """Extract requirements from skill manifest."""
        reqs = []
        
        # Check execution mode
        if self.skill.execution == "direct_execute":
            # Direct execute skills need minimal
            pass
        elif self.skill.execution == "llm_only":
            reqs.append(Requirement(
                name="cloud_llm",
                type="bool",
                description="Cloud LLM access for complex reasoning",
                required=False,
                permission_needed=PermissionType.CLOUD
            ))
        
        # Per-skill requirements from manifest
        # (future: manifest will have requirements field)
        
        return reqs
    
    def get_permission(self, ptype: PermissionType) -> Optional[Permission]:
        """Get a permission by type."""
        for perm in self.permissions:
            if perm.type == ptype:
                return perm
        return None
    
    def has_permission(self, ptype: PermissionType) -> bool:
        """Check if a permission is granted."""
        perm = self.get_permission(ptype)
        return perm is not None and perm.granted
    
    def grant_permission(self, ptype: PermissionType, scope: str = "full"):
        """Grant a permission."""
        perm = self.get_permission(ptype)
        if perm:
            perm.granted = True
            perm.scope = scope
        else:
            self.permissions.append(Permission(
                type=ptype,
                granted=True,
                scope=scope
            ))
    
    def revoke_permission(self, ptype: PermissionType):
        """Revoke a permission."""
        perm = self.get_permission(ptype)
        if perm:
            perm.granted = False
    
    def set_data(self, key: str, value: Any):
        """Store data for the skill."""
        self.data[key] = value
    
    def get_data(self, key: str, default: Any = None) -> Any:
        """Retrieve stored data."""
        return self.data.get(key, default)
    
    def has_data(self, key: str) -> bool:
        """Check if data exists."""
        return key in self.data
    
    def can_execute(self) -> tuple[bool, List[str]]:
        """
        Check if skill can execute.
        
        Returns: (can_execute, list_of_missing_things)
        """
        if not self.enabled:
            return False, ["Skill is disabled"]
        
        missing = []
        
        # Check required permissions
        for req in self.requirements:
            if req.required:
                if req.permission_needed:
                    if not self.has_permission(req.permission_needed):
                        missing.append(f"Permission: {req.permission_needed.value}")
                elif req.skill_needed:
                    # Check if another skill provides this
                    if not self.has_data(req.name):
                        missing.append(f"Data: {req.name} (from {req.skill_needed})")
                else:
                    # Direct data requirement
                    if not self.has_data(req.name):
                        if req.required:
                            missing.append(f"Data: {req.name}")
        
        return len(missing) == 0, missing
    
    def get_missing(self) -> Dict[str, Any]:
        """Get what's needed for execution."""
        missing = {
            "permissions": [],
            "data": [],
            "setup": []
        }
        
        for req in self.requirements:
            if req.required:
                if req.permission_needed and not self.has_permission(req.permission_needed):
                    missing["permissions"].append({
                        "type": req.permission_needed.value,
                        "description": req.description,
                        "ask": f"Grant {req.permission_needed.value} access for {self.skill.name}?"
                    })
                elif not self.has_data(req.name):
                    if req.skill_needed:
                        missing["setup"].append({
                            "requirement": req.name,
                            "skill": req.skill_needed,
                            "description": req.description
                        })
                    else:
                        missing["data"].append({
                            "name": req.name,
                            "type": req.type,
                            "description": req.description
                        })
        
        return missing
    
    def setup_prompts(self) -> List[Dict[str, str]]:
        """
        Generate prompts to ask user for setup.
        
        These prompts are what the admin LLM shows to user.
        """
        missing = self.get_missing()
        prompts = []
        
        for perm in missing["permissions"]:
            prompts.append({
                "type": "permission",
                "question": perm["ask"],
                "options": ["Yes, grant", "No, skip"],
                "on_accept": f"grant_permission:{perm['type']}",
                "on_reject": f"revoke_permission:{perm['type']}"
            })
        
        for data in missing["data"]:
            prompts.append({
                "type": "input",
                "question": f"{self.skill.name} needs: {data['description']}",
                "input_type": data["type"],
                "store_as": data["name"]
            })
        
        return prompts
    
    def mark_used(self):
        """Record skill usage."""
        self.last_used = datetime.now().isoformat()
        self.use_count += 1
    
    def to_dict(self) -> Dict:
        return {
            "skill_name": self.skill.name,
            "enabled": self.enabled,
            "setup_complete": self.setup_complete,
            "requirements": [r.to_dict() for r in self.requirements],
            "permissions": [p.to_dict() for p in self.permissions],
            "data": self.data,  # Note: sensitive data should be encrypted
            "last_used": self.last_used,
            "use_count": self.use_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict, skill: SkillManifest) -> "SkillWrapper":
        """Create from dictionary."""
        reqs = [Requirement(**r) for r in data.get("requirements", [])]
        perms = [Permission(
            type=PermissionType(p["type"]),
            granted=p["granted"],
            granted_at=p.get("granted_at", ""),
            scope=p.get("scope", "full")
        ) for p in data.get("permissions", [])]
        
        return cls(
            skill=skill,
            requirements=reqs,
            permissions=perms,
            data=data.get("data", {}),
            enabled=data.get("enabled", True),
            setup_complete=data.get("setup_complete", False),
            last_used=data.get("last_used", ""),
            use_count=data.get("use_count", 0)
        )


class WrapperRegistry:
    """
    Registry of all skill wrappers.
    
    Manages skill setup, permissions, and execution readiness.
    """
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or self._get_default_path()
        self.wrappers: Dict[str, SkillWrapper] = {}
        self._load()
    
    def _get_default_path(self) -> Path:
        """Get default storage path."""
        from dumclaw.config import Config
        try:
            cfg = Config.load()
            return cfg.get_path("skills") / "wrappers.json"
        except:
            return Path.home() / ".dumclaw" / "skills" / "wrappers.json"
    
    def register(self, skill: SkillManifest) -> SkillWrapper:
        """Register a skill wrapper."""
        if skill.name in self.wrappers:
            return self.wrappers[skill.name]
        
        wrapper = SkillWrapper(skill=skill)
        self.wrappers[skill.name] = wrapper
        self._save()
        return wrapper
    
    def get(self, skill_name: str) -> Optional[SkillWrapper]:
        """Get a wrapper by skill name."""
        return self.wrappers.get(skill_name)
    
    def list_all(self) -> List[SkillWrapper]:
        """List all registered wrappers."""
        return list(self.wrappers.values())
    
    def list_ready(self) -> List[SkillWrapper]:
        """List wrappers that can execute."""
        ready = []
        for w in self.wrappers.values():
            can_exec, _ = w.can_execute()
            if can_exec:
                ready.append(w)
        return ready
    
    def list_needs_setup(self) -> List[SkillWrapper]:
        """List wrappers that need setup."""
        needs_setup = []
        for w in self.wrappers.values():
            if not w.setup_complete:
                needs_setup.append(w)
        return needs_setup
    
    def get_onboarding_prompts(self) -> List[Dict[str, Any]]:
        """
        Get all onboarding prompts needed.
        
        This is what the admin LLM uses to set up Dumclaw.
        """
        prompts = []
        
        for wrapper in self.list_needs_setup():
            for prompt in wrapper.setup_prompts():
                prompt["skill"] = wrapper.skill.name
                prompts.append(prompt)
        
        return prompts
    
    def _save(self):
        """Save wrappers to disk."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            name: w.to_dict() 
            for name, w in self.wrappers.items()
        }
        with open(self.storage_path, "w") as f:
            json.dump(data, f, indent=2)
    
    def _load(self):
        """Load wrappers from disk."""
        if not self.storage_path.exists():
            return
        
        try:
            with open(self.storage_path) as f:
                data = json.load(f)
            
            # Need to reload skills to reconstruct wrappers
            from dumclaw.skills import discover_skills
            
            skills = discover_skills()
            
            for name, wdata in data.items():
                skill = skills.get(name)
                if skill:
                    self.wrappers[name] = SkillWrapper.from_dict(wdata, skill)
        except Exception as e:
            print(f"Error loading wrappers: {e}")
    
    def execute_wrapper(self, skill_name: str, action: str, params: Dict[str, Any]) -> tuple[bool, Any, str]:
        """
        Execute a skill through its wrapper.
        
        Returns: (success, result, reply_hint)
        """
        wrapper = self.get(skill_name)
        if not wrapper:
            return False, None, f"Skill {skill_name} not found"
        
        can_exec, missing = wrapper.can_execute()
        if not can_exec:
            return False, None, f"Missing: {', '.join(missing)}"
        
        wrapper.mark_used()
        
        # TODO: Execute the skill
        # For now, return a placeholder
        return True, {"status": "executed"}, f"{skill_name} completed"


def create_dm_wrapper(user_npub: Optional[str] = None) -> SkillWrapper:
    """Create a pre-configured DM skill wrapper."""
    from dumclaw.skills.manifest import SkillManifest
    
    skill = SkillManifest(
        name="dm",
        description="Send direct messages via Nostr",
        triggers=["dm", "message", "send to", "tell"]
    )
    
    wrapper = SkillWrapper(skill=skill)
    
    # DM skill requirements
    wrapper.requirements = [
        Requirement(
            name="admin_npub",
            type="npub",
            description="Your Nostr public key",
            required=True,
            default=user_npub
        ),
        Requirement(
            name="contacts",
            type="list",
            description="Contact list for finding recipients",
            required=False,
            permission_needed=PermissionType.CONTACTS,
            skill_needed="contacts"
        ),
    ]
    
    if user_npub:
        wrapper.set_data("admin_npub", user_npub)
        wrapper.requirements[0].status = RequirementStatus.MET
    
    return wrapper


def create_contacts_wrapper() -> SkillWrapper:
    """Create a pre-configured contacts skill wrapper."""
    from dumclaw.skills.manifest import SkillManifest
    
    skill = SkillManifest(
        name="contacts",
        description="Manage Nostr contacts",
        triggers=["contacts", "contact"]
    )
    
    wrapper = SkillWrapper(skill=skill)
    
    wrapper.requirements = [
        Requirement(
            name="admin_npub",
            type="npub",
            description="Your Nostr public key",
            required=True,
            permission_needed=PermissionType.NOSTR
        ),
    ]
    
    wrapper.permissions = [
        Permission(type=PermissionType.NOSTR, granted=False)
    ]
    
    return wrapper


if __name__ == "__main__":
    # Test
    wrapper = create_dm_wrapper()
    print(f"DM Wrapper: {wrapper.skill.name}")
    print(f"Can execute: {wrapper.can_execute()}")
    print(f"Missing: {wrapper.get_missing()}")
    print(f"Setup prompts: {wrapper.setup_prompts()}")
