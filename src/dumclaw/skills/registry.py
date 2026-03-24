"""
Dumclaw v2 - Skills Registry
Skill discovery and management
"""

import os
import json
import importlib.util
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Optional, Callable

@dataclass
class Skill:
    """Represents a Dumclaw skill."""
    name: str
    version: str
    description: str
    directory: Path
    manifest: Dict
    execute_func: Optional[Callable] = None

class SkillRegistry:
    """Manages skill discovery and loading."""
    
    def __init__(self, skills_dir: Optional[Path] = None):
        if skills_dir:
            self.skills_dir = skills_dir
        else:
            from dumclaw.config import Config
            cfg = Config.load()
            self.skills_dir = cfg.get_path("skills") or Path.home() / ".dumclaw" / "skills"
        
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        self._cache = {}
    
    def discover(self) -> Dict[str, Skill]:
        """Discover all installed skills."""
        skills = {}
        
        for item in self.skills_dir.iterdir():
            if item.is_dir() and (item / "manifest.json").exists():
                try:
                    skill = self._load_skill(item)
                    if skill:
                        skills[skill.name] = skill
                except Exception as e:
                    print(f"Error loading skill {item.name}: {e}")
        
        self._cache = skills
        return skills
    
    def _load_skill(self, skill_dir: Path) -> Optional[Skill]:
        """Load a skill from its directory."""
        manifest_path = skill_dir / "manifest.json"
        
        with open(manifest_path) as f:
            manifest = json.load(f)
        
        # Load execute function
        execute_func = None
        entrypoint = manifest.get("entrypoint", "execute.py")
        execute_path = skill_dir / entrypoint
        
        if execute_path.exists():
            try:
                spec = importlib.util.spec_from_file_location("skill", execute_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                execute_func = getattr(module, "execute", None)
            except Exception as e:
                print(f"Error loading execute.py in {skill_dir.name}: {e}")
        
        return Skill(
            name=manifest.get("name", skill_dir.name),
            version=manifest.get("version", "0.0.0"),
            description=manifest.get("description", ""),
            directory=skill_dir,
            manifest=manifest,
            execute_func=execute_func
        )
    
    def get(self, name: str) -> Optional[Skill]:
        """Get a skill by name."""
        if not self._cache:
            self.discover()
        return self._cache.get(name)
    
    def list(self):
        """List all installed skills."""
        skills = self.discover()
        
        if not skills:
            print("No skills installed.")
            print(f"Skills directory: {self.skills_dir}")
            return
        
        print(f"\nInstalled skills ({len(skills)}):\n")
        for name, skill in skills.items():
            print(f"  {name} v{skill.version}")
            print(f"    {skill.description}")
            print()
    
    def install(self, name: str):
        """Install a skill (placeholder)."""
        print(f"Installing skill: {name}")
        print("Skill installation not yet implemented.")
        print(f"Place skill in: {self.skills_dir}")
    
    def remove(self, name: str):
        """Remove a skill (placeholder)."""
        print(f"Removing skill: {name}")
        print("Skill removal not yet implemented.")
    
    def execute(self, name: str, **kwargs):
        """Execute a skill by name."""
        skill = self.get(name)
        
        if not skill:
            raise ValueError(f"Skill not found: {name}")
        
        if not skill.execute_func:
            raise ValueError(f"Skill has no execute function: {name}")
        
        return skill.execute_func(**kwargs)


def discover_skills() -> Dict[str, Skill]:
    """Convenience function to discover skills."""
    return SkillRegistry().discover()


def load_skill(name: str) -> Optional[Skill]:
    """Convenience function to load a skill."""
    return SkillRegistry().get(name)


if __name__ == "__main__":
    registry = SkillRegistry()
    registry.list()
