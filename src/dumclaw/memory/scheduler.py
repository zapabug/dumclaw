"""
Dumclaw v2 - Embedding Scheduler
Idle-aware scheduling for embedding creation
"""

import time
import threading
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Callable, List
from dataclasses import dataclass
from enum import Enum

from dumclaw.config import Config
from dumclaw.memory.embedding import EmbeddingPipeline

class SchedulerMode(Enum):
    OFF = "off"
    SCHEDULED = "scheduled"
    IDLE_AWARE = "idle_aware"
    SMART = "smart"

@dataclass
class SchedulerConfig:
    mode: SchedulerMode = SchedulerMode.IDLE_AWARE
    idle_threshold_minutes: int = 30
    batch_size: int = 50
    max_runtime_minutes: int = 60
    preferred_hours: List[int] = None
    max_hour: int = 6
    
    def __post_init__(self):
        if self.preferred_hours is None:
            self.preferred_hours = [2, 3, 4, 5]

class EmbeddingScheduler:
    """
    Schedules embedding creation during idle times.
    Supports scheduled (cron-like) and idle-aware modes.
    """
    
    def __init__(
        self,
        pipeline: Optional[EmbeddingPipeline] = None,
        config: Optional[SchedulerConfig] = None,
        db_path: Optional[Path] = None
    ):
        self.pipeline = pipeline or EmbeddingPipeline()
        self.config = config or SchedulerConfig()
        
        if db_path:
            self.db_path = db_path
        else:
            try:
                cfg = Config.load()
                self.db_path = cfg.get_path("data") / "memory.db"
            except:
                self.db_path = Path("data/memory.db")
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_activity = datetime.now()
        self._activity_callbacks: List[Callable] = []
    
    def record_activity(self):
        """Record user activity to track idle time."""
        self._last_activity = datetime.now()
        for callback in self._activity_callbacks:
            try:
                callback()
            except Exception as e:
                print(f"Warning: Activity callback failed: {e}")
    
    def add_activity_callback(self, callback: Callable):
        """Add a callback to be called on user activity."""
        self._activity_callbacks.append(callback)
    
    def is_idle(self) -> bool:
        """Check if system has been idle for configured threshold."""
        idle_time = datetime.now() - self._last_activity
        threshold = timedelta(minutes=self.config.idle_threshold_minutes)
        return idle_time >= threshold
    
    def is_within_preferred_hours(self) -> bool:
        """Check if current hour is in preferred embedding hours."""
        current_hour = datetime.now().hour
        return current_hour in self.config.preferred_hours
    
    def _get_pending_count(self) -> int:
        """Get count of interactions needing embeddings."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT COUNT(*) FROM interactions i
            LEFT JOIN embeddings e ON i.id = e.interaction_id
            WHERE e.id IS NULL
        """)
        
        count = cursor.fetchone()[0]
        conn.close()
        
        return count
    
    def should_run(self) -> bool:
        """Determine if embedding should run now."""
        if self.config.mode == SchedulerMode.OFF:
            return False
        
        if self.config.mode == SchedulerMode.SCHEDULED:
            return self.is_within_preferred_hours()
        
        if self.config.mode == SchedulerMode.IDLE_AWARE:
            return self.is_idle()
        
        if self.config.mode == SchedulerMode.SMART:
            return self.is_idle() or self.is_within_preferred_hours()
        
        return False
    
    def run_batch(self, batch_size: Optional[int] = None) -> dict:
        """Process a batch of pending embeddings."""
        if batch_size is None:
            batch_size = self.config.batch_size
        
        pending = self._get_pending_count()
        if pending == 0:
            return {"processed": 0, "remaining": 0, "success": 0, "failed": 0}
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT i.id, i.user_message, i.agent_response
            FROM interactions i
            LEFT JOIN embeddings e ON i.id = e.interaction_id
            WHERE e.id IS NULL
            ORDER BY i.id
            LIMIT ?
        """, (batch_size,))
        
        rows = cursor.fetchall()
        conn.close()
        
        stats = {"processed": len(rows), "remaining": pending - len(rows), "success": 0, "failed": 0}
        
        for row in rows:
            text = f"{row['user_message']} {row['agent_response']}"
            
            vector = self.pipeline.embed_and_store(row["id"], text)
            if vector:
                stats["success"] += 1
            else:
                stats["failed"] += 1
        
        return stats
    
    def run_until_complete(self, max_runtime: Optional[int] = None) -> dict:
        """Run embedding until all pending are done or time limit reached."""
        if max_runtime is None:
            max_runtime = self.config.max_runtime_minutes * 60
        
        start_time = time.time()
        total_stats = {"batches": 0, "total_processed": 0, "total_success": 0, "total_failed": 0}
        
        while time.time() - start_time < max_runtime:
            if not self.should_run():
                break
            
            batch_stats = self.run_batch()
            total_stats["batches"] += 1
            total_stats["total_processed"] += batch_stats["processed"]
            total_stats["total_success"] += batch_stats["success"]
            total_stats["total_failed"] += batch_stats["failed"]
            
            if batch_stats["remaining"] == 0:
                break
            
            time.sleep(1)
        
        return total_stats
    
    def _scheduler_loop(self):
        """Main scheduler loop running in background thread."""
        check_interval = 60
        
        while self._running:
            if self.should_run():
                stats = self.run_batch()
                if stats["processed"] > 0:
                    print(f"Embedding batch: {stats['success']} success, {stats['failed']} failed")
            
            for _ in range(check_interval):
                if not self._running:
                    break
                time.sleep(1)
    
    def start_background(self):
        """Start background scheduler thread."""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._thread.start()
    
    def stop_background(self):
        """Stop background scheduler thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
    
    def get_status(self) -> dict:
        """Get scheduler status."""
        pending = self._get_pending_count()
        
        return {
            "mode": self.config.mode.value,
            "running": self._running,
            "pending_embeddings": pending,
            "idle_threshold_minutes": self.config.idle_threshold_minutes,
            "preferred_hours": self.config.preferred_hours,
            "last_activity": self._last_activity.isoformat(),
            "is_idle": self.is_idle(),
            "within_preferred_hours": self.is_within_preferred_hours(),
        }
    
    def set_mode(self, mode: SchedulerMode):
        """Change scheduler mode."""
        self.config.mode = mode
    
    def set_idle_threshold(self, minutes: int):
        """Set idle threshold in minutes."""
        self.config.idle_threshold_minutes = minutes
    
    def set_preferred_hours(self, hours: List[int]):
        """Set preferred hours for scheduled embedding."""
        self.config.preferred_hours = hours


def create_scheduler_from_config() -> EmbeddingScheduler:
    """Create scheduler from dumclaw config."""
    try:
        cfg = Config.load()
        mode_str = cfg.get("embedding_scheduler", "idle_aware")
        
        mode_map = {
            "off": SchedulerMode.OFF,
            "scheduled": SchedulerMode.SCHEDULED,
            "idle_aware": SchedulerMode.IDLE_AWARE,
            "smart": SchedulerMode.SMART,
        }
        
        mode = mode_map.get(mode_str, SchedulerMode.IDLE_AWARE)
        
        config = SchedulerConfig(
            mode=mode,
            idle_threshold_minutes=cfg.get_int("embedding_idle_minutes", 30),
            batch_size=cfg.get_int("embedding_batch_size", 50),
        )
        
        return EmbeddingScheduler(config=config)
    except:
        return EmbeddingScheduler()
