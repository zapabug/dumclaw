"""
Dumclaw v2 - ContextVM Client
Wrapper for ContextVM integration via CVMI CLI
"""

import json
import subprocess
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from dumclaw.config import Config

class CVMIInstallStatus(Enum):
    NOT_INSTALLED = "not_installed"
    INSTALLED = "installed"
    UNKNOWN = "unknown"

@dataclass
class CVMIConfig:
    relay: str
    timeout: int = 30
    retries: int = 3

class CVMIClient:
    """
    Wrapper for ContextVM integration via CVMI CLI.
    Since ContextVM SDK is TypeScript, we call cvmi CLI via subprocess.
    """
    
    DEFAULT_RELAYS = [
        "wss://relay.contextvm.org",
        "wss://relay2.contextvm.org",
        "wss://cvm.relay.d寝",
    ]
    
    def __init__(
        self,
        config: Optional[CVMIConfig] = None,
        cvmi_path: Optional[Path] = None
    ):
        self.config = config or self._load_config()
        self.cvmi_path = cvmi_path or self._find_cvmi()
    
    def _load_config(self) -> CVMIConfig:
        """Load CVMI config from dumclaw config."""
        try:
            cfg = Config.load()
            relay = cfg.get("contextvm.relay", self.DEFAULT_RELAYS[0])
            return CVMIConfig(relay=relay)
        except:
            return CVMIConfig(relay=self.DEFAULT_RELAYS[0])
    
    def _find_cvmi(self) -> Optional[Path]:
        """Find CVMI CLI binary."""
        paths = [
            Path.home() / ".local" / "bin" / "cvmi",
            Path.home() / "bin" / "cvmi",
            Path("/usr/local/bin/cvmi"),
            Path("/usr/bin/cvmi"),
        ]
        
        for path in paths:
            if path.exists():
                return path
        
        if shutil.which("cvmi"):
            return Path(shutil.which("cvmi"))
        
        return None
    
    def is_available(self) -> bool:
        """Check if CVMI CLI is available."""
        return self.cvmi_path is not None
    
    def _run_command(
        self,
        args: List[str],
        timeout: Optional[int] = None
    ) -> Dict[str, Any]:
        """Run CVMI command and return parsed JSON output."""
        if not self.cvmi_path:
            return {"error": "CVMI not installed", "code": "NOT_INSTALLED"}
        
        timeout = timeout or self.config.timeout
        
        try:
            result = subprocess.run(
                [str(self.cvmi_path)] + args,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            if result.returncode != 0:
                return {
                    "error": result.stderr.strip(),
                    "code": "COMMAND_FAILED",
                    "returncode": result.returncode
                }
            
            if result.stdout.strip():
                try:
                    return json.loads(result.stdout)
                except json.JSONDecodeError:
                    return {"output": result.stdout.strip()}
            
            return {"success": True}
        
        except subprocess.TimeoutExpired:
            return {"error": "Command timed out", "code": "TIMEOUT"}
        except Exception as e:
            return {"error": str(e), "code": "EXCEPTION"}
    
    def _run_command_raw(
        self,
        args: List[str],
        timeout: Optional[int] = None
    ) -> subprocess.CompletedProcess:
        """Run CVMI command and return raw output."""
        if not self.cvmi_path:
            raise RuntimeError("CVMI not installed")
        
        timeout = timeout or self.config.timeout
        
        return subprocess.run(
            [str(self.cvmi_path)] + args,
            capture_output=True,
            text=True,
            timeout=timeout
        )
    
    def status(self) -> Dict[str, Any]:
        """Check CVMI status."""
        if not self.cvmi_path:
            return {
                "available": False,
                "installed": False,
                "message": "CVMI not found. Install: npm install -g @contextvm/cvmi"
            }
        
        result = self._run_command(["status"])
        
        return {
            "available": True,
            "installed": True,
            "config": {
                "relay": self.config.relay,
                "timeout": self.config.timeout,
            },
            "status": result
        }
    
    def init(self, npub: str, name: str) -> Dict[str, Any]:
        """Initialize CVMI with agent identity."""
        return self._run_command([
            "init",
            "--npub", npub,
            "--name", name,
            "--relay", self.config.relay
        ])
    
    def search(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Search ContextVM marketplace."""
        args = ["search", query, "--limit", str(limit)]
        
        if category:
            args.extend(["--category", category])
        
        args.extend(["--relay", self.config.relay])
        
        return self._run_command(args)
    
    def get_workaround(self, id: str) -> Dict[str, Any]:
        """Get workaround details by ID."""
        return self._run_command([
            "get",
            "--id", id,
            "--relay", self.config.relay
        ])
    
    def publish_workaround(
        self,
        title: str,
        problem: str,
        solution: str,
        code_snippet: str = "",
        category: str = "general",
        price_sats: int = 0
    ) -> Dict[str, Any]:
        """Publish a workaround to ContextVM."""
        args = [
            "publish",
            "--title", title,
            "--problem", problem,
            "--solution", solution,
            "--category", category,
            "--price", str(price_sats),
            "--relay", self.config.relay
        ]
        
        if code_snippet:
            args.extend(["--code", code_snippet])
        
        return self._run_command(args)
    
    def buy_workaround(self, id: str) -> Dict[str, Any]:
        """Purchase a workaround (initiates payment flow)."""
        return self._run_command([
            "buy",
            "--id", id,
            "--relay", self.config.relay
        ])
    
    def list_categories(self) -> Dict[str, Any]:
        """List available workaround categories."""
        return self._run_command(["categories", "--relay", self.config.relay])
    
    def list_skills(self, category: Optional[str] = None) -> Dict[str, Any]:
        """List available skills."""
        args = ["skills"]
        
        if category:
            args.extend(["--category", category])
        
        args.extend(["--relay", self.config.relay])
        
        return self._run_command(args)
    
    def install_skill(self, id: str) -> Dict[str, Any]:
        """Install a skill from marketplace."""
        return self._run_command(["install", "--id", id])
    
    def uninstall_skill(self, id: str) -> Dict[str, Any]:
        """Uninstall a skill."""
        return self._run_command(["uninstall", "--id", id])
    
    def get_wallet_balance(self) -> Dict[str, Any]:
        """Get wallet balance."""
        return self._run_command(["wallet", "balance"])
    
    def create_invoice(self, amount_sats: int, memo: str = "") -> Dict[str, Any]:
        """Create a Lightning invoice for receiving sats."""
        args = ["invoice", "create", "--amount", str(amount_sats)]
        
        if memo:
            args.extend(["--memo", memo])
        
        return self._run_command(args)
    
    def pay_invoice(self, invoice: str) -> Dict[str, Any]:
        """Pay a Lightning invoice."""
        return self._run_command(["pay", "--invoice", invoice])
    
    def relay_status(self) -> Dict[str, Any]:
        """Check relay connectivity."""
        return self._run_command(["relay", "status", "--relay", self.config.relay])
    
    def install_help() -> str:
        """Return installation instructions."""
        return """
To install CVMI CLI:

1. Node.js required (v18+)
   npm install -g @contextvm/cvmi

Or using npx:
   npx @contextvm/cvmi status

For more info: https://github.com/ContextVM/cvmi
"""


def get_client() -> Optional[CVMIClient]:
    """Get CVMI client instance."""
    client = CVMIClient()
    if not client.is_available():
        return None
    return client


def check_installation() -> CVMIInstallStatus:
    """Check if CVMI is installed."""
    client = CVMIClient()
    if client.is_available():
        return CVMIInstallStatus.INSTALLED
    
    if shutil.which("npm"):
        return CVMIInstallStatus.NOT_INSTALLED
    
    return CVMIInstallStatus.UNKNOWN
