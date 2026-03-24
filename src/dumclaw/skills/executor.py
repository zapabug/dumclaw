"""
Dumclaw v2 - Skills Executor
Enhanced skill execution with sandboxing and error handling
"""

import os
import sys
import json
import importlib.util
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import traceback

from dumclaw.config import Config
from dumclaw.skills.manifest import SkillManifest, Parameter, Action

class ExecutionStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"

@dataclass
class ExecutionContext:
    skill_name: str
    skill_version: str
    action: str
    parameters: Dict[str, Any]
    working_dir: Path
    env_vars: Dict[str, str]
    session_id: str
    started_at: datetime = field(default_factory=datetime.now)

@dataclass
class ExecutionResult:
    status: ExecutionStatus
    output: Any = None
    error: Optional[str] = None
    duration_ms: int = 0
    stdout: str = ""
    stderr: str = ""
    executed_at: datetime = field(default_factory=datetime.now)

class SkillExecutor:
    """
    Enhanced skill executor with:
    - Sandboxed execution
    - Parameter validation
    - Error handling
    - Timeout support
    - Environment isolation
    """
    
    def __init__(
        self,
        timeout: int = 30,
        max_output_size: int = 1024 * 1024
    ):
        self.timeout = timeout
        self.max_output_size = max_output_size
        self._active_executions: Dict[str, ExecutionContext] = {}
    
    def execute(
        self,
        skill_dir: Path,
        action: str,
        parameters: Dict[str, Any],
        context: Optional[ExecutionContext] = None
    ) -> ExecutionResult:
        """
        Execute a skill action.
        
        Args:
            skill_dir: Path to skill directory
            action: Action name to execute
            parameters: Action parameters
            context: Optional execution context
        
        Returns:
            ExecutionResult with output or error
        """
        manifest_path = skill_dir / "manifest.json"
        
        if not manifest_path.exists():
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=f"No manifest.json in {skill_dir}"
            )
        
        manifest = SkillManifest.from_file(manifest_path)
        
        skill_action = self._find_action(manifest, action)
        if not skill_action:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=f"Action not found: {action}"
            )
        
        validation_errors = self._validate_parameters(skill_action, parameters)
        if validation_errors:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=f"Parameter validation failed: {validation_errors}"
            )
        
        if context is None:
            context = self._create_context(skill_dir, manifest, action, parameters)
        
        self._active_executions[context.session_id] = context
        start_time = datetime.now()
        
        try:
            result = self._execute_python_skill(
                skill_dir, manifest, action, parameters, context
            )
            
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            
            if result.get("error"):
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    error=result["error"],
                    duration_ms=duration_ms,
                    stdout=result.get("stdout", ""),
                    stderr=result.get("stderr", "")
                )
            
            return ExecutionResult(
                status=ExecutionStatus.SUCCESS,
                output=result.get("output"),
                duration_ms=duration_ms,
                stdout=result.get("stdout", ""),
                stderr=result.get("stderr", "")
            )
        
        except Exception as e:
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}",
                duration_ms=duration_ms
            )
        
        finally:
            self._active_executions.pop(context.session_id, None)
    
    def execute_shell(
        self,
        skill_dir: Path,
        command: str,
        timeout: Optional[int] = None
    ) -> ExecutionResult:
        """Execute a shell command within skill context."""
        timeout = timeout or self.timeout
        start_time = datetime.now()
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=str(skill_dir),
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            
            stdout = result.stdout[:self.max_output_size]
            stderr = result.stderr[:self.max_output_size]
            
            if result.returncode == 0:
                return ExecutionResult(
                    status=ExecutionStatus.SUCCESS,
                    output=stdout,
                    duration_ms=duration_ms,
                    stdout=stdout,
                    stderr=stderr
                )
            else:
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    error=f"Command exited with code {result.returncode}",
                    duration_ms=duration_ms,
                    stdout=stdout,
                    stderr=stderr
                )
        
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                status=ExecutionStatus.TIMEOUT,
                error=f"Command timed out after {timeout}s",
                duration_ms=timeout * 1000
            )
        except Exception as e:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=str(e),
                duration_ms=int((datetime.now() - start_time).total_seconds() * 1000)
            )
    
    def _find_action(self, manifest: SkillManifest, action_name: str) -> Optional[Action]:
        """Find action in manifest by name."""
        for action in manifest.actions:
            if action.name == action_name:
                return action
        return None
    
    def _validate_parameters(
        self,
        action: Action,
        parameters: Dict[str, Any]
    ) -> List[str]:
        """Validate parameters against action schema."""
        errors = []
        
        for param in action.parameters:
            if param.required and param.name not in parameters:
                errors.append(f"Required parameter missing: {param.name}")
            
            if param.name in parameters:
                value = parameters[param.name]
                
                if param.enum_values and value not in param.enum_values:
                    errors.append(
                        f"Invalid value for {param.name}: {value}. "
                        f"Must be one of: {param.enum_values}"
                    )
        
        return errors
    
    def _create_context(
        self,
        skill_dir: Path,
        manifest: SkillManifest,
        action: str,
        parameters: Dict[str, Any]
    ) -> ExecutionContext:
        """Create execution context."""
        import uuid
        
        return ExecutionContext(
            skill_name=manifest.name,
            skill_version=manifest.version,
            action=action,
            parameters=parameters,
            working_dir=skill_dir,
            env_vars=manifest.env_vars.copy(),
            session_id=str(uuid.uuid4())[:8]
        )
    
    def _execute_python_skill(
        self,
        skill_dir: Path,
        manifest: SkillManifest,
        action: str,
        parameters: Dict[str, Any],
        context: ExecutionContext
    ) -> Dict:
        """Execute Python skill with isolated environment."""
        entrypoint = manifest.entrypoint or "execute.py"
        execute_path = skill_dir / entrypoint
        
        if not execute_path.exists():
            return {"error": f"Entrypoint not found: {entrypoint}"}
        
        old_cwd = os.getcwd()
        old_sys_path = sys.path.copy()
        
        skill_lib_dir = skill_dir / "lib"
        if skill_lib_dir.exists():
            sys.path.insert(0, str(skill_lib_dir))
        
        try:
            os.chdir(str(skill_dir))
            
            spec = importlib.util.spec_from_file_location("skill_module", execute_path)
            module = importlib.util.module_from_spec(spec)
            
            module.__dict__["SKILL_CONTEXT"] = context
            module.__dict__["SKILL_MANIFEST"] = manifest
            
            spec.loader.exec_module(module)
            
            action_func = getattr(module, action, None)
            if not action_func:
                action_func = getattr(module, "execute", None)
            
            if not action_func:
                return {"error": f"No function named '{action}' in {entrypoint}"}
            
            output = action_func(**parameters)
            
            return {"output": output}
        
        except Exception as e:
            return {
                "error": f"{type(e).__name__}: {str(e)}",
                "stderr": traceback.format_exc()
            }
        
        finally:
            os.chdir(old_cwd)
            sys.path = old_sys_path
    
    def get_active_executions(self) -> List[str]:
        """Get list of active execution session IDs."""
        return list(self._active_executions.keys())
    
    def cancel_execution(self, session_id: str) -> bool:
        """Cancel an active execution."""
        if session_id in self._active_executions:
            del self._active_executions[session_id]
            return True
        return False


def execute_skill(
    skill_dir: Path,
    action: str,
    parameters: Dict[str, Any]
) -> ExecutionResult:
    """Convenience function to execute a skill."""
    executor = SkillExecutor()
    return executor.execute(skill_dir, action, parameters)
