"""Cron job skills for Dumclaw."""

from __future__ import annotations

from typing import Any

from .base import BaseSkill, SkillResult, SkillScope
from .cron_scheduler import get_scheduler


class CronListSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "cron_list"

    @property
    def description(self) -> str:
        return "List all scheduled cron jobs"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="cron")

    async def execute(self, **kwargs: Any) -> SkillResult:
        try:
            scheduler = get_scheduler()
            jobs = scheduler.list_jobs()

            if not jobs:
                return SkillResult(success=True, message="No cron jobs scheduled.")

            lines = []
            for job in jobs:
                status = "enabled" if job.enabled else "disabled"
                last = "never" if job.last_run == 0 else f"{int(job.last_run)}s ago"
                lines.append(
                    f"- {job.name} | skill: {job.skill} | schedule: {job.schedule} "
                    f"| {status} | last: {last} (id:{job.id})"
                )
            return SkillResult(success=True, message="\n".join(lines))
        except Exception as e:
            return SkillResult(success=False, message=f"Error listing cron jobs: {e}")


class CronAddSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "cron_add"

    @property
    def description(self) -> str:
        return "Schedule a new cron job"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="cron")

    async def execute(self, name: str, schedule: str, skill: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not name or not schedule or not skill:
            return SkillResult(success=False, message="name, schedule, and skill are required")

        valid_skills = {"system_status", "tasks_list", "memory_search"}
        if skill not in valid_skills:
            return SkillResult(
                success=False, message=f"Invalid skill. Choose from: {', '.join(valid_skills)}"
            )

        try:
            scheduler = get_scheduler()
            job_id = scheduler.add_job(name, schedule, skill)
            return SkillResult(success=True, message=f"Cron job created: {job_id}")
        except Exception as e:
            return SkillResult(success=False, message=f"Error creating cron job: {e}")


class CronEnableSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "cron_enable"

    @property
    def description(self) -> str:
        return "Enable a cron job"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="cron")

    async def execute(self, job_id: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not job_id:
            return SkillResult(success=False, message="job_id is required")

        try:
            scheduler = get_scheduler()
            if scheduler.enable_job(job_id):
                return SkillResult(success=True, message=f"Cron job enabled: {job_id}")
            return SkillResult(success=False, message=f"Job not found: {job_id}")
        except Exception as e:
            return SkillResult(success=False, message=f"Error enabling cron job: {e}")


class CronDisableSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "cron_disable"

    @property
    def description(self) -> str:
        return "Disable a cron job"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="cron")

    async def execute(self, job_id: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not job_id:
            return SkillResult(success=False, message="job_id is required")

        try:
            scheduler = get_scheduler()
            if scheduler.disable_job(job_id):
                return SkillResult(success=True, message=f"Cron job disabled: {job_id}")
            return SkillResult(success=False, message=f"Job not found: {job_id}")
        except Exception as e:
            return SkillResult(success=False, message=f"Error disabling cron job: {e}")


class CronDeleteSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "cron_delete"

    @property
    def description(self) -> str:
        return "Delete a cron job"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="cron")

    async def execute(self, job_id: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not job_id:
            return SkillResult(success=False, message="job_id is required")

        try:
            scheduler = get_scheduler()
            if scheduler.delete_job(job_id):
                return SkillResult(success=True, message=f"Cron job deleted: {job_id}")
            return SkillResult(success=False, message=f"Job not found: {job_id}")
        except Exception as e:
            return SkillResult(success=False, message=f"Error deleting cron job: {e}")


def get_cron_list_skill() -> CronListSkill:
    return CronListSkill()


def get_cron_add_skill() -> CronAddSkill:
    return CronAddSkill()


def get_cron_enable_skill() -> CronEnableSkill:
    return CronEnableSkill()


def get_cron_disable_skill() -> CronDisableSkill:
    return CronDisableSkill()


def get_cron_delete_skill() -> CronDeleteSkill:
    return CronDeleteSkill()
