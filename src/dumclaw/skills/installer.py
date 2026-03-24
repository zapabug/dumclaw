"""
Dumclaw v2 - Skills Installer
One-click skill installation from various sources
"""

import json
import shutil
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
import zipfile
import tarfile

from dumclaw.config import Config
from dumclaw.skills.manifest import SkillManifest, validate_manifest
from dumclaw.contextvm import CEP8PaymentHandler

class InstallSource(Enum):
    MARKETPLACE = "marketplace"
    LOCAL_FILE = "local_file"
    URL = "url"
    GIT = "git"
    DIRECTORY = "directory"

@dataclass
class InstallResult:
    success: bool
    skill_name: str
    source: str
    path: Optional[Path] = None
    message: str = ""
    error: Optional[str] = None

class DependencyResolver:
    """Resolves and installs skill dependencies."""
    
    def __init__(self):
        self._installed: Dict[str, bool] = {}
    
    def install(self, dependency: Dict) -> bool:
        """Install a single dependency."""
        name = dependency.get("name", "")
        version = dependency.get("version", "")
        
        if name in self._installed:
            return True
        
        source_type = dependency.get("source", "pip")
        
        try:
            if source_type == "pip":
                return self._install_pip(name, version)
            elif source_type == "npm":
                return self._install_npm(name, version)
            elif source_type == "system":
                return self._install_system(name)
            
            return False
        except Exception:
            return False
    
    def _install_pip(self, name: str, version: str) -> bool:
        """Install Python package via pip."""
        package = f"{name}=={version}" if version else name
        
        try:
            subprocess.run(
                ["pip", "install", package],
                capture_output=True,
                check=True
            )
            self._installed[name] = True
            return True
        except subprocess.CalledProcessError:
            return False
    
    def _install_npm(self, name: str, version: str) -> bool:
        """Install Node.js package via npm."""
        package = f"{name}@{version}" if version else name
        
        try:
            subprocess.run(
                ["npm", "install", "-g", package],
                capture_output=True,
                check=True
            )
            self._installed[name] = True
            return True
        except subprocess.CalledProcessError:
            return False
    
    def _install_system(self, name: str) -> bool:
        """Install system package."""
        import platform
        system = platform.system().lower()
        
        if system == "linux":
            try:
                subprocess.run(
                    ["sudo", "apt-get", "install", "-y", name],
                    capture_output=True,
                    check=True
                )
                return True
            except subprocess.CalledProcessError:
                return False
        
        return False

class SkillInstaller:
    """
    One-click skill installer.
    Supports installation from marketplace, URLs, local files, and git.
    """
    
    def __init__(self, skills_dir: Optional[Path] = None):
        self.skills_dir = skills_dir or self._get_skills_dir()
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        self.resolver = DependencyResolver()
        self._payment = CEP8PaymentHandler()
    
    def _get_skills_dir(self) -> Path:
        """Get skills directory from config."""
        try:
            cfg = Config.load()
            return cfg.get_path("skills") or Path.home() / ".dumclaw" / "skills"
        except:
            return Path.home() / ".dumclaw" / "skills"
    
    def install(
        self,
        source: str,
        source_type: Optional[InstallSource] = None,
        skill_id: Optional[str] = None,
        skip_dependencies: bool = False,
        force: bool = False
    ) -> InstallResult:
        """
        Install a skill from various sources.
        
        Args:
            source: Source identifier (URL, path, git repo, etc.)
            source_type: Type of source (auto-detected if None)
            skill_id: Marketplace skill ID (for paid skills)
            skip_dependencies: Skip dependency installation
            force: Overwrite existing skill
        
        Returns:
            InstallResult with status
        """
        if source_type is None:
            source_type = self._detect_source(source)
        
        if source_type == InstallSource.MARKETPLACE:
            return self._install_from_marketplace(source, skill_id)
        elif source_type == InstallSource.URL:
            return self._install_from_url(source, force)
        elif source_type == InstallSource.LOCAL_FILE:
            return self._install_from_file(Path(source), force)
        elif source_type == InstallSource.GIT:
            return self._install_from_git(source, force)
        elif source_type == InstallSource.DIRECTORY:
            return self._install_from_directory(Path(source), force)
        
        return InstallResult(
            success=False,
            skill_name="",
            source=source,
            error=f"Unknown source type: {source_type}"
        )
    
    def _detect_source(self, source: str) -> InstallSource:
        """Detect source type from source string."""
        if source.startswith("http://") or source.startswith("https://"):
            if source.endswith((".zip", ".tar", ".gz", ".tgz")):
                return InstallSource.URL
            return InstallSource.URL
        
        if source.startswith("git+") or source.startswith("git://") or source.endswith(".git"):
            return InstallSource.GIT
        
        path = Path(source)
        if path.is_file():
            return InstallSource.LOCAL_FILE
        if path.is_dir():
            return InstallSource.DIRECTORY
        
        return InstallSource.MARKETPLACE
    
    def _install_from_marketplace(
        self,
        skill_id: str,
        workaround_id: Optional[str] = None
    ) -> InstallResult:
        """Install from ContextVM marketplace."""
        from dumclaw.contextvm import get_client, MarketplaceSearcher
        
        client = get_client()
        if not client:
            return InstallResult(
                success=False,
                skill_name=skill_id,
                source="marketplace",
                error="CVMI not installed. Install: npm install -g @contextvm/cvmi"
            )
        
        if workaround_id:
            if not self._payment.can_afford(0):
                return InstallResult(
                    success=False,
                    skill_name=skill_id,
                    source="marketplace",
                    error="Insufficient funds for purchase"
                )
        
        result = client.install_skill(skill_id)
        
        if "error" in result:
            return InstallResult(
                success=False,
                skill_name=skill_id,
                source="marketplace",
                error=result["error"]
            )
        
        skill_name = result.get("name", skill_id)
        dest_dir = self.skills_dir / skill_name
        
        return InstallResult(
            success=True,
            skill_name=skill_name,
            source="marketplace",
            path=dest_dir,
            message=f"Installed skill: {skill_name}"
        )
    
    def _install_from_url(self, url: str, force: bool) -> InstallResult:
        """Install from URL (zip/tarball)."""
        skill_name = self._extract_name_from_url(url)
        dest_dir = self.skills_dir / skill_name
        
        if dest_dir.exists() and not force:
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source=url,
                error=f"Skill already exists at {dest_dir}. Use --force to overwrite."
            )
        
        try:
            temp_dir = self._download_archive(url, skill_name)
            
            manifest_path = temp_dir / "manifest.json"
            if not manifest_path.exists():
                return InstallResult(
                    success=False,
                    skill_name=skill_name,
                    source=url,
                    error="No manifest.json found in archive"
                )
            
            manifest = SkillManifest.from_file(manifest_path)
            
            if manifest.name:
                final_dir = self.skills_dir / manifest.name
            else:
                final_dir = dest_dir
            
            if final_dir.exists() and force:
                shutil.rmtree(final_dir)
            
            shutil.copytree(temp_dir, final_dir)
            shutil.rmtree(temp_dir)
            
            return InstallResult(
                success=True,
                skill_name=manifest.name or skill_name,
                source=url,
                path=final_dir,
                message=f"Installed {manifest.name or skill_name} v{manifest.version}"
            )
        
        except Exception as e:
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source=url,
                error=str(e)
            )
    
    def _install_from_file(self, file_path: Path, force: bool) -> InstallResult:
        """Install from local archive file."""
        if not file_path.exists():
            return InstallResult(
                success=False,
                skill_name="",
                source=str(file_path),
                error=f"File not found: {file_path}"
            )
        
        temp_name = file_path.stem
        temp_dir = self.skills_dir / f".install_{temp_name}"
        
        try:
            if file_path.suffix == ".zip":
                with zipfile.ZipFile(file_path, "r") as z:
                    z.extractall(temp_dir)
            elif file_path.suffix in [".tar", ".gz", ".tgz"]:
                with tarfile.open(file_path, "r") as t:
                    t.extractall(temp_dir)
            else:
                return InstallResult(
                    success=False,
                    skill_name="",
                    source=str(file_path),
                    error=f"Unsupported archive format: {file_path.suffix}"
                )
            
            manifest_path = temp_dir / "manifest.json"
            if not manifest_path.exists():
                return InstallResult(
                    success=False,
                    skill_name="",
                    source=str(file_path),
                    error="No manifest.json found in archive"
                )
            
            manifest = SkillManifest.from_file(manifest_path)
            final_dir = self.skills_dir / manifest.name
            
            if final_dir.exists() and force:
                shutil.rmtree(final_dir)
            
            shutil.copytree(temp_dir, final_dir)
            shutil.rmtree(temp_dir)
            
            return InstallResult(
                success=True,
                skill_name=manifest.name,
                source=str(file_path),
                path=final_dir,
                message=f"Installed {manifest.name} v{manifest.version}"
            )
        
        except Exception as e:
            return InstallResult(
                success=False,
                skill_name="",
                source=str(file_path),
                error=str(e)
            )
    
    def _install_from_git(self, git_url: str, force: bool) -> InstallResult:
        """Install from git repository."""
        skill_name = git_url.split("/")[-1].replace(".git", "")
        dest_dir = self.skills_dir / skill_name
        
        if dest_dir.exists() and not force:
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source=git_url,
                error=f"Skill already exists. Use --force to update."
            )
        
        try:
            subprocess.run(
                ["git", "clone", "--depth", "1", git_url, str(dest_dir)],
                capture_output=True,
                check=True
            )
            
            manifest_path = dest_dir / "manifest.json"
            if not manifest_path.exists():
                shutil.rmtree(dest_dir)
                return InstallResult(
                    success=False,
                    skill_name=skill_name,
                    source=git_url,
                    error="No manifest.json found in repository"
                )
            
            manifest = SkillManifest.from_file(manifest_path)
            
            return InstallResult(
                success=True,
                skill_name=manifest.name,
                source=git_url,
                path=dest_dir,
                message=f"Installed {manifest.name} from git"
            )
        
        except subprocess.CalledProcessError as e:
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source=git_url,
                error=f"Git clone failed: {e.stderr}"
            )
    
    def _install_from_directory(self, source_dir: Path, force: bool) -> InstallResult:
        """Install from local directory."""
        if not source_dir.is_dir():
            return InstallResult(
                success=False,
                skill_name="",
                source=str(source_dir),
                error=f"Not a directory: {source_dir}"
            )
        
        manifest_path = source_dir / "manifest.json"
        if not manifest_path.exists():
            return InstallResult(
                success=False,
                skill_name="",
                source=str(source_dir),
                error="No manifest.json found"
            )
        
        validation = validate_manifest(manifest_path)
        if not validation["valid"]:
            return InstallResult(
                success=False,
                skill_name="",
                source=str(source_dir),
                error=f"Invalid manifest: {validation['errors']}"
            )
        
        manifest = SkillManifest.from_file(manifest_path)
        dest_dir = self.skills_dir / manifest.name
        
        if dest_dir.exists() and not force:
            return InstallResult(
                success=False,
                skill_name=manifest.name,
                source=str(source_dir),
                error="Skill already exists. Use --force to overwrite."
            )
        
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        
        shutil.copytree(source_dir, dest_dir)
        
        return InstallResult(
            success=True,
            skill_name=manifest.name,
            source=str(source_dir),
            path=dest_dir,
            message=f"Installed {manifest.name} v{manifest.version}"
        )
    
    def _download_archive(self, url: str, name: str) -> Path:
        """Download archive to temp directory."""
        temp_dir = self.skills_dir / f".download_{name}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        temp_file = temp_dir / "archive"
        
        try:
            urllib.request.urlretrieve(url, temp_file)
            
            if url.endswith(".zip"):
                with zipfile.ZipFile(temp_file, "r") as z:
                    z.extractall(temp_dir)
            else:
                with tarfile.open(temp_file, "r") as t:
                    t.extractall(temp_dir)
            
            temp_file.unlink()
            
            contents = list(temp_dir.iterdir())
            if len(contents) == 1 and contents[0].is_dir():
                return contents[0]
            
            return temp_dir
        
        except Exception:
            shutil.rmtree(temp_dir)
            raise
    
    def _extract_name_from_url(self, url: str) -> str:
        """Extract skill name from URL."""
        name = url.split("/")[-1]
        for ext in [".zip", ".tar", ".gz", ".tgz"]:
            if name.endswith(ext):
                name = name[:-len(ext)]
        return name
    
    def uninstall(self, skill_name: str) -> InstallResult:
        """Uninstall a skill."""
        skill_dir = self.skills_dir / skill_name
        
        if not skill_dir.exists():
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source="local",
                error=f"Skill not found: {skill_name}"
            )
        
        try:
            shutil.rmtree(skill_dir)
            return InstallResult(
                success=True,
                skill_name=skill_name,
                source="local",
                message=f"Uninstalled {skill_name}"
            )
        except Exception as e:
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source="local",
                error=str(e)
            )
    
    def update(self, skill_name: str) -> InstallResult:
        """Update a skill from its source."""
        skill_dir = self.skills_dir / skill_name
        
        if not skill_dir.exists():
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source="local",
                error=f"Skill not found: {skill_name}"
            )
        
        manifest_path = skill_dir / "manifest.json"
        if not manifest_path.exists():
            return InstallResult(
                success=False,
                skill_name=skill_name,
                source="local",
                error="No manifest.json found"
            )
        
        manifest = SkillManifest.from_file(manifest_path)
        repo_url = manifest.repository
        
        if repo_url:
            git_url = repo_url if repo_url.startswith("git") else f"https://{repo_url}"
            return self._install_from_git(git_url, force=True)
        
        return InstallResult(
            success=False,
            skill_name=skill_name,
            source="local",
            error="No repository URL in manifest"
        )


def install_skill(
    source: str,
    source_type: Optional[str] = None,
    force: bool = False
) -> InstallResult:
    """Convenience function to install a skill."""
    installer = SkillInstaller()
    stype = InstallSource(source_type) if source_type else None
    return installer.install(source, stype, force=force)


def uninstall_skill(skill_name: str) -> InstallResult:
    """Convenience function to uninstall a skill."""
    installer = SkillInstaller()
    return installer.uninstall(skill_name)
