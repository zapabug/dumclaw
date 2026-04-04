"""Tests for Dumclaw cron skills."""

import tempfile
from pathlib import Path

import pytest

from dumclaw.skills.cron import (
    CronAddSkill,
    CronDisableSkill,
    CronEnableSkill,
    CronListSkill,
)
from dumclaw.skills.cron_scheduler import CronJob, CronScheduler


@pytest.fixture
def temp_cron_file(monkeypatch):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        temp_path = Path(f.name)
    monkeypatch.setattr("dumclaw.skills.cron_scheduler.CRON_FILE", temp_path)
    yield temp_path
    temp_path.unlink(missing_ok=True)


class TestCronScheduler:
    """Tests for CronScheduler."""

    def test_scheduler_creation(self, temp_cron_file):
        scheduler = CronScheduler()
        assert scheduler is not None

    def test_add_job(self, temp_cron_file):
        scheduler = CronScheduler()
        job_id = scheduler.add_job("Test", "every 1h", "system_status")
        assert job_id is not None
        assert "cron_" in job_id

    def test_list_jobs_empty(self, temp_cron_file):
        scheduler = CronScheduler()
        assert len(scheduler.list_jobs()) == 0

    def test_add_and_list_jobs(self, temp_cron_file):
        scheduler = CronScheduler()
        scheduler.add_job("Test", "every 1h", "system_status")
        jobs = scheduler.list_jobs()
        assert len(jobs) == 1
        assert jobs[0].name == "Test"

    def test_enable_job(self, temp_cron_file):
        scheduler = CronScheduler()
        job_id = scheduler.add_job("Test", "every 1h", "system_status")
        scheduler.disable_job(job_id)
        result = scheduler.enable_job(job_id)
        assert result is True

    def test_disable_job(self, temp_cron_file):
        scheduler = CronScheduler()
        job_id = scheduler.add_job("Test", "every 1h", "system_status")
        result = scheduler.disable_job(job_id)
        assert result is True
        assert scheduler.list_jobs()[0].enabled is False

    def test_delete_job(self, temp_cron_file):
        scheduler = CronScheduler()
        job_id = scheduler.add_job("Test", "every 1h", "system_status")
        result = scheduler.delete_job(job_id)
        assert result is True
        assert len(scheduler.list_jobs()) == 0

    def test_parse_interval_hours(self, temp_cron_file):
        scheduler = CronScheduler()
        assert scheduler._parse_interval("every 1h") == 3600
        assert scheduler._parse_interval("every 2h") == 7200

    def test_parse_interval_minutes(self, temp_cron_file):
        scheduler = CronScheduler()
        assert scheduler._parse_interval("every 30m") == 1800

    def test_parse_interval_presets(self, temp_cron_file):
        scheduler = CronScheduler()
        assert scheduler._parse_interval("hourly") == 3600
        assert scheduler._parse_interval("daily") == 86400


class TestCronJob:
    """Tests for CronJob dataclass."""

    def test_cron_job_to_dict(self):
        job = CronJob(id="test", name="Test", schedule="hourly", skill="test")
        data = job.to_dict()
        assert data["id"] == "test"
        assert data["name"] == "Test"
        assert data["schedule"] == "hourly"

    def test_cron_job_from_dict(self):
        data = {
            "id": "test",
            "name": "Test",
            "schedule": "hourly",
            "skill": "test",
            "enabled": True,
            "last_run": 0,
            "next_run": 0,
            "status": "idle",
            "last_result": "",
        }
        job = CronJob.from_dict(data)
        assert job.id == "test"
        assert job.name == "Test"


class TestCronSkills:
    """Tests for cron skills."""

    def test_cron_list_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("cron_list")
        assert skill is not None

    def test_cron_add_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("cron_add")
        assert skill is not None

    def test_cron_enable_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("cron_enable")
        assert skill is not None

    def test_cron_disable_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("cron_disable")
        assert skill is not None

    def test_cron_delete_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("cron_delete")
        assert skill is not None


class TestCronListSkill:
    """Tests for cron_list skill."""

    @pytest.mark.asyncio
    async def test_list_empty(self, temp_cron_file):
        skill = CronListSkill()
        result = await skill.execute()
        assert result.success is True
        assert "No cron jobs" in result.message


class TestCronAddSkill:
    """Tests for cron_add skill."""

    @pytest.mark.asyncio
    async def test_add_success(self, temp_cron_file):
        skill = CronAddSkill()
        result = await skill.execute(name="Test", schedule="hourly", skill="system_status")
        assert result.success is True
        assert "created" in result.message.lower()

    @pytest.mark.asyncio
    async def test_add_invalid_skill(self, temp_cron_file):
        skill = CronAddSkill()
        result = await skill.execute(name="Test", schedule="hourly", skill="invalid_skill")
        assert result.success is False
        assert "Invalid skill" in result.message


class TestCronEnableSkill:
    """Tests for cron_enable skill."""

    @pytest.mark.asyncio
    async def test_enable_not_found(self, temp_cron_file):
        skill = CronEnableSkill()
        result = await skill.execute(job_id="nonexistent")
        assert result.success is False


class TestCronDisableSkill:
    """Tests for cron_disable skill."""

    @pytest.mark.asyncio
    async def test_disable_not_found(self, temp_cron_file):
        skill = CronDisableSkill()
        result = await skill.execute(job_id="nonexistent")
        assert result.success is False
