"""System information skills for Dumclaw."""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass
from typing import Any

from .base import BaseSkill, SkillResult, SkillScope


@dataclass
class SystemStatus:
    hostname: str
    platform: str
    cpu_cores: int
    cpu_load: str
    ram_used_mb: int
    ram_total_mb: int
    ram_percent: int
    disk_used_gb: float
    disk_total_gb: float
    disk_percent: int
    gpu_info: str
    uptime: str


def get_system_status() -> SystemStatus:
    """Get comprehensive system status."""
    hostname = platform.node()
    system = platform.system()

    cpu_count = os.cpu_count() or 4
    try:
        load = os.getloadavg()
        cpu_load = f"{load[0]:.1f}/{load[1]:.1f}/{load[2]:.1f}"
    except OSError:
        cpu_load = "N/A"

    ram_total_mb = 0
    ram_used_mb = 0
    ram_percent = 0
    try:
        import psutil

        mem = psutil.virtual_memory()
        ram_total_mb = round(mem.total / (1024**2))
        ram_used_mb = round(mem.used / (1024**2))
        ram_percent = int(mem.percent)
    except ImportError:
        pass

    disk_total_gb = 0.0
    disk_used_gb = 0.0
    disk_percent = 0
    try:
        usage = shutil.disk_usage("/")
        disk_total_gb = round(usage.total / (1024**3), 1)
        disk_used_gb = round(usage.used / (1024**3), 1)
        disk_percent = round((usage.used / usage.total) * 100)
    except OSError:
        pass

    gpu_info = "No GPU"
    try:
        import subprocess

        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            parts = result.stdout.strip().split(", ")
            if len(parts) >= 3:
                gpu_info = f"{parts[0]}C, {parts[1].strip()}MB/{parts[2].strip()}MB"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    uptime = "N/A"
    try:
        with open("/proc/uptime") as f:
            seconds = float(f.read().split()[0])
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            uptime = f"{hours}h {minutes}m"
    except (OSError, ValueError):
        pass

    return SystemStatus(
        hostname=hostname,
        platform=system,
        cpu_cores=cpu_count,
        cpu_load=cpu_load,
        ram_used_mb=ram_used_mb,
        ram_total_mb=ram_total_mb,
        ram_percent=ram_percent,
        disk_used_gb=disk_used_gb,
        disk_total_gb=disk_total_gb,
        disk_percent=disk_percent,
        gpu_info=gpu_info,
        uptime=uptime,
    )


class SystemStatusSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "system_status"

    @property
    def description(self) -> str:
        return "Get system status: CPU, RAM, disk, GPU, uptime"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="system")

    async def execute(self, **kwargs: Any) -> SkillResult:
        try:
            status = get_system_status()
            output = (
                f"Host: {status.hostname} ({status.platform})\n"
                f"CPU: {status.cpu_cores} cores, load {status.cpu_load}\n"
                f"RAM: {status.ram_used_mb}MB / {status.ram_total_mb}MB ({status.ram_percent}%)\n"
                f"Disk: {status.disk_used_gb}GB / {status.disk_total_gb}GB ({status.disk_percent}%)\n"
                f"GPU: {status.gpu_info}\n"
                f"Uptime: {status.uptime}"
            )
            return SkillResult(success=True, message=output)
        except Exception as e:
            return SkillResult(success=False, message=f"Error getting system status: {e}")


def get_system_status_skill() -> SystemStatusSkill:
    return SystemStatusSkill()
