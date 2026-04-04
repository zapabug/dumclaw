"""Tests for Dumclaw runtime management."""

import asyncio

import pytest

from dumclaw.runtime.runtime import (
    ModelInfo,
    ModelLoadState,
    RuntimeResources,
    RuntimeState,
    get_runtime_manager,
    reset_runtime_manager,
)


@pytest.fixture(autouse=True)
def clean_runtime():
    reset_runtime_manager()
    yield
    reset_runtime_manager()


class TestRuntimeManager:
    """Tests for RuntimeManager."""

    def test_initial_state(self):
        manager = get_runtime_manager()
        assert manager.state == RuntimeState.STOPPED

    def test_get_status_dict(self):
        manager = get_runtime_manager()
        status = manager.get_status_dict()
        assert "state" in status
        assert status["state"] == "stopped"

    def test_start_runtime(self):
        manager = get_runtime_manager()
        result = asyncio.run(manager.start())
        assert result is True
        assert manager.state == RuntimeState.RUNNING

    def test_stop_runtime(self):
        manager = get_runtime_manager()
        asyncio.run(manager.start())
        result = asyncio.run(manager.stop())
        assert result is True
        assert manager.state == RuntimeState.STOPPED

    def test_uptime_zero_when_stopped(self):
        manager = get_runtime_manager()
        assert manager.uptime == 0

    def test_uptime_positive_when_running(self):
        manager = get_runtime_manager()
        asyncio.run(manager.start())
        assert manager.uptime > 0
        asyncio.run(manager.stop())

    def test_pause_resume(self):
        manager = get_runtime_manager()
        asyncio.run(manager.start())
        result = asyncio.run(manager.pause())
        assert result is True
        assert manager.state == RuntimeState.PAUSED

        result = asyncio.run(manager.resume())
        assert result is True
        assert manager.state == RuntimeState.RUNNING
        asyncio.run(manager.stop())

    def test_pause_when_not_running(self):
        manager = get_runtime_manager()
        result = asyncio.run(manager.pause())
        assert result is False

    def test_record_requests(self):
        manager = get_runtime_manager()
        manager.record_request()
        manager.record_request()
        status = manager.get_status()
        assert status.total_requests == 2

    def test_record_conversation(self):
        manager = get_runtime_manager()
        manager.record_conversation()
        status = manager.get_status()
        assert status.conversation_count == 1


class TestModelInfo:
    """Tests for ModelInfo."""

    def test_model_info_default(self):
        info = ModelInfo(name="test-model")
        assert info.name == "test-model"
        assert info.state == ModelLoadState.UNLOADED

    def test_model_info_loaded(self):
        info = ModelInfo(name="granite4:1b", state=ModelLoadState.LOADED)
        assert info.state == ModelLoadState.LOADED


class TestRuntimeResources:
    """Tests for RuntimeResources."""

    def test_resources_creation(self):
        resources = RuntimeResources(
            timestamp=123456.0,
            ram_used_mb=4000,
            ram_total_mb=16000,
            ram_percent=25.0,
            disk_used_gb=100.0,
            disk_total_gb=500.0,
            cpu_percent=10.0,
        )
        assert resources.ram_used_mb == 4000
        assert resources.ram_percent == 25.0


class TestRuntimeState:
    """Tests for RuntimeState enum."""

    def test_all_states(self):
        assert RuntimeState.STOPPED.value == "stopped"
        assert RuntimeState.STARTING.value == "starting"
        assert RuntimeState.RUNNING.value == "running"
        assert RuntimeState.PAUSED.value == "paused"
        assert RuntimeState.ERROR.value == "error"


class TestModelLoadState:
    """Tests for ModelLoadState enum."""

    def test_all_states(self):
        assert ModelLoadState.UNLOADED.value == "unloaded"
        assert ModelLoadState.LOADING.value == "loading"
        assert ModelLoadState.LOADED.value == "loaded"
        assert ModelLoadState.ERROR.value == "error"


class TestObserverPattern:
    """Tests for observer pattern."""

    def test_subscribe_unsubscribe(self):
        manager = get_runtime_manager()
        callback_called = []

        def callback(status):
            callback_called.append(status)

        manager.subscribe(callback)
        asyncio.run(manager.start())
        manager.unsubscribe(callback)
        asyncio.run(manager.stop())

        assert len(callback_called) > 0

    def test_observer_exception_handled(self):
        manager = get_runtime_manager()

        def bad_callback(status):
            raise Exception("test error")

        manager.subscribe(bad_callback)
        result = asyncio.run(manager.start())
        manager.unsubscribe(bad_callback)
        asyncio.run(manager.stop())
        assert result is True


class TestGetRuntimeManager:
    """Tests for get_runtime_manager singleton."""

    def test_singleton(self):
        m1 = get_runtime_manager()
        m2 = get_runtime_manager()
        assert m1 is m2

    def test_reset(self):
        m1 = get_runtime_manager()
        reset_runtime_manager()
        m2 = get_runtime_manager()
        assert m1 is not m2
