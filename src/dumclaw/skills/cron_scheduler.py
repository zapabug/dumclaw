"""Cron scheduler for Dumclaw - background task execution."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CRON_FILE = Path.home() / ".dumclaw" / "cron_jobs.json"


@dataclass
class CronJob:
    id: str
    name: str
    schedule: str
    skill: str
    enabled: bool = True
    last_run: float = 0
    next_run: float = 0
    status: str = "idle"
    last_result: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> CronJob:
        return CronJob(**data)


class CronScheduler:
    """Background asyncio scheduler for cron jobs."""

    def __init__(self) -> None:
        self._jobs: dict[str, CronJob] = {}
        self._running = False
        self._task: asyncio.Task[None] | None = None
        self._handlers: dict[str, Callable[..., Any]] = {}
        self._load()

    def register_handler(self, skill_name: str, handler: Callable[..., Any]) -> None:
        self._handlers[skill_name] = handler

    def _load(self) -> None:
        if not CRON_FILE.exists():
            return
        try:
            data = json.loads(CRON_FILE.read_text())
            self._jobs = {j["id"]: CronJob.from_dict(j) for j in data}
            logger.info(f"Loaded {len(self._jobs)} cron jobs")
        except Exception as e:
            logger.error(f"Failed to load cron jobs: {e}")

    def _save(self) -> None:
        CRON_FILE.parent.mkdir(parents=True, exist_ok=True)
        try:
            CRON_FILE.write_text(json.dumps([j.to_dict() for j in self._jobs.values()], indent=2))
        except Exception as e:
            logger.error(f"Failed to save cron jobs: {e}")

    def add_job(self, name: str, schedule: str, skill: str) -> str:
        job_id = f"cron_{int(time.time())}"
        job = CronJob(
            id=job_id,
            name=name,
            schedule=schedule,
            skill=skill,
            enabled=True,
            next_run=self._parse_next_run(schedule),
        )
        self._jobs[job_id] = job
        self._save()
        return job_id

    def list_jobs(self) -> list[CronJob]:
        return list(self._jobs.values())

    def enable_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self._jobs[job_id].enabled = True
            self._jobs[job_id].next_run = self._parse_next_run(self._jobs[job_id].schedule)
            self._save()
            return True
        return False

    def disable_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self._jobs[job_id].enabled = False
            self._save()
            return True
        return False

    def delete_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            del self._jobs[job_id]
            self._save()
            return True
        return False

    def _parse_interval(self, schedule: str) -> float:
        """Parse schedule string to seconds."""
        schedule = schedule.lower().strip()

        patterns = [
            (r"every\s*(\d+)\s*h(?:our)?s?", 3600),
            (r"every\s*(\d+)\s*m(?:in)?s?", 60),
            (r"every\s*(\d+)\s*s(?:ec)?s?", 1),
            (r"hourly", 3600),
            (r"daily", 86400),
            (r"weekly", 604800),
        ]

        for pattern, multiplier in patterns:
            match = re.search(pattern, schedule)
            if match:
                if multiplier == 3600 and "hourly" in schedule:
                    return 3600
                if match.groups():
                    return int(match.group(1)) * multiplier
                return multiplier

        m = re.search(r"(\d+)h", schedule)
        if m:
            return int(m.group(1)) * 3600
        m = re.search(r"(\d+)m", schedule)
        if m:
            return int(m.group(1)) * 60

        return 0

    def _parse_next_run(self, schedule: str) -> float:
        interval = self._parse_interval(schedule)
        if interval > 0:
            return time.time() + interval
        return 0

    def _should_run(self, job: CronJob, now: float) -> bool:
        if not job.enabled:
            return False
        if job.next_run == 0:
            return False
        return now >= job.next_run

    async def start(self) -> None:
        """Start the background scheduler loop."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("Cron scheduler started")

    async def stop(self) -> None:
        """Stop the background scheduler loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Cron scheduler stopped")

    async def _run_loop(self) -> None:
        while self._running:
            try:
                now = time.time()
                for job in self._jobs.values():
                    if self._should_run(job, now):
                        await self._execute_job(job)
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cron loop error: {e}")
                await asyncio.sleep(10)

    async def _execute_job(self, job: CronJob) -> None:
        logger.info(f"Executing cron job: {job.name}")
        job.status = "running"

        try:
            handler = self._handlers.get(job.skill)
            if handler:
                await handler()
                job.last_result = "success"
            else:
                job.last_result = f"No handler for skill: {job.skill}"
        except Exception as e:
            job.last_result = f"error: {e}"
            logger.error(f"Cron job failed: {job.name} - {e}")

        job.last_run = time.time()
        job.status = "idle"
        job.next_run = self._parse_next_run(job.schedule)
        self._save()


_scheduler: CronScheduler | None = None


def get_scheduler() -> CronScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = CronScheduler()
    return _scheduler
