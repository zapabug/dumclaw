"""
Dumclaw v2 - Skills System
Enhanced skills with CVMI compatibility and one-click installation

Key features for v2.2:
- Skill names = user trigger phrases (post, dm, weather, etc.)
- Intent + expression matching with fallback chain
- LLM babysitting: validate routing, catch mistakes
- Tier-based skill loading
- SkillWrapper: THE framework for admin-level cloud execution
"""

from .registry import (
    SkillRegistry,
    Skill,
    discover_skills,
    load_skill,
)

from .manifest import (
    SkillManifest,
    ManifestVersion,
    SkillCategory,
    TierRequirement,
    ExecutionMode,
    ModelSize,
    SkillSource,
    Parameter,
    Action,
    Dependency,
    Resource,
    create_manifest,
    validate_manifest,
)

from .router import (
    SkillRouter,
    RouteContext,
    MatchResult,
    MatchConfidence,
    create_router,
)

from .wrapper import (
    SkillWrapper,
    WrapperRegistry,
    Requirement,
    Permission,
    PermissionType,
    RequirementStatus,
    create_dm_wrapper,
    create_contacts_wrapper,
)

from .onboarding import (
    SkillOnboarding,
    OnboardingStep,
    OnboardingPrompt,
    OnboardingResult,
    run_onboarding,
)

from .explorer import (
    SkillsExplorer,
    SkillListing,
    SkillPreview,
    ExplorerResult,
    explore_skills,
)

from .installer import (
    SkillInstaller,
    InstallSource,
    InstallResult,
    DependencyResolver,
    install_skill,
    uninstall_skill,
)

from .executor import (
    SkillExecutor,
    ExecutionContext,
    ExecutionResult,
    ExecutionStatus,
    execute_skill,
)

__all__ = [
    # Registry
    "SkillRegistry",
    "Skill",
    "discover_skills",
    "load_skill",
    
    # Manifest
    "SkillManifest",
    "ManifestVersion",
    "SkillCategory",
    "TierRequirement",
    "ExecutionMode",
    "ModelSize",
    "SkillSource",
    "Parameter",
    "Action",
    "Dependency",
    "Resource",
    "create_manifest",
    "validate_manifest",
    
    # Router
    "SkillRouter",
    "RouteContext",
    "MatchResult",
    "MatchConfidence",
    "create_router",
    
    # Wrapper (admin framework)
    "SkillWrapper",
    "WrapperRegistry",
    "Requirement",
    "Permission",
    "PermissionType",
    "RequirementStatus",
    "create_dm_wrapper",
    "create_contacts_wrapper",
    
    # Onboarding
    "SkillOnboarding",
    "OnboardingStep",
    "OnboardingPrompt",
    "OnboardingResult",
    "run_onboarding",
    
    # Explorer
    "SkillsExplorer",
    "SkillListing",
    "SkillPreview",
    "ExplorerResult",
    "explore_skills",
    
    # Installer
    "SkillInstaller",
    "InstallSource",
    "InstallResult",
    "DependencyResolver",
    "install_skill",
    "uninstall_skill",
    
    # Executor
    "SkillExecutor",
    "ExecutionContext",
    "ExecutionResult",
    "ExecutionStatus",
    "execute_skill",
]
