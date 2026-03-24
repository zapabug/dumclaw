"""
Dumclaw v2 - Skills System
Enhanced skills with CVMI compatibility and one-click installation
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
    Parameter,
    Action,
    Dependency,
    Resource,
    create_manifest,
    validate_manifest,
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
    "Parameter",
    "Action",
    "Dependency",
    "Resource",
    "create_manifest",
    "validate_manifest",
    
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
