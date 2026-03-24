"""
Dumclaw v2 - Habit Learner
Learns user activity patterns to optimize scheduling
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict
from dataclasses import dataclass, asdict

from dumclaw.config import Config

@dataclass
class HourlyPattern:
    hour: int
    activity_count: int
    avg_session_length: float
    is_active: bool

@dataclass
class WeeklyPattern:
    day_of_week: int
    activity_count: int
    peak_hour: int
    is_active: bool

@dataclass
class HabitProfile:
    typical_start_hour: int
    typical_end_hour: int
    most_active_day: int
    preferred_session_length: int
    weekly_activity: List[int]
    hourly_activity: List[int]

class HabitLearner:
    """
    Learns user activity patterns from interaction history.
    Used to optimize embedding scheduling and agent availability.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        if db_path:
            self.db_path = db_path
        else:
            try:
                cfg = Config.load()
                self.db_path = cfg.get_path("data") / "memory.db"
            except:
                self.db_path = Path("data/memory.db")
        
        self._init_db()
    
    def _init_db(self):
        """Initialize habit tracking tables."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS habit_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_name TEXT NOT NULL,
                data TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                session_id TEXT,
                activity_type TEXT,
                duration_seconds INTEGER
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_activity_timestamp 
            ON activity_log(timestamp)
        """)
        
        conn.commit()
        conn.close()
    
    def record_activity(self, session_id: str, activity_type: str = "interaction"):
        """Record user activity."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO activity_log (session_id, activity_type)
            VALUES (?, ?)
        """, (session_id, activity_type))
        
        conn.commit()
        conn.close()
    
    def learn_hourly_patterns(self, days: int = 14) -> List[HourlyPattern]:
        """Learn hourly activity patterns."""
        cutoff = datetime.now() - timedelta(days=days)
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT strftime('%H', timestamp) as hour, COUNT(*) as count
            FROM activity_log
            WHERE timestamp >= ?
            GROUP BY hour
            ORDER BY hour
        """, (cutoff.isoformat(),))
        
        rows = cursor.fetchall()
        conn.close()
        
        hourly_counts = {int(row["hour"]): row["count"] for row in rows}
        
        max_count = max(hourly_counts.values()) if hourly_counts else 1
        threshold = max_count * 0.2
        
        patterns = []
        for hour in range(24):
            count = hourly_counts.get(hour, 0)
            patterns.append(HourlyPattern(
                hour=hour,
                activity_count=count,
                avg_session_length=0.0,
                is_active=count >= threshold,
            ))
        
        return patterns
    
    def learn_weekly_patterns(self, weeks: int = 8) -> List[WeeklyPattern]:
        """Learn weekly activity patterns."""
        cutoff = datetime.now() - timedelta(weeks=weeks)
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT strftime('%w', timestamp) as day, COUNT(*) as count
            FROM activity_log
            WHERE timestamp >= ?
            GROUP BY day
            ORDER BY day
        """, (cutoff.isoformat(),))
        
        rows = cursor.fetchall()
        conn.close()
        
        daily_counts = {int(row["day"]): row["count"] for row in rows}
        
        max_count = max(daily_counts.values()) if daily_counts else 1
        
        patterns = []
        for day in range(7):
            count = daily_counts.get(day, 0)
            patterns.append(WeeklyPattern(
                day_of_week=day,
                activity_count=count,
                peak_hour=0,
                is_active=count >= max_count * 0.3,
            ))
        
        return patterns
    
    def get_habit_profile(self) -> HabitProfile:
        """Generate complete habit profile."""
        hourly = self.learn_hourly_patterns()
        weekly = self.learn_weekly_patterns()
        
        weekly_activity = [p.activity_count for p in weekly]
        hourly_activity = [p.activity_count for p in hourly]
        
        active_hours = [p.hour for p in hourly if p.is_active]
        typical_start = min(active_hours) if active_hours else 9
        typical_end = max(active_hours) if active_hours else 22
        
        most_active_day = 0
        max_activity = 0
        for p in weekly:
            if p.activity_count > max_activity:
                max_activity = p.activity_count
                most_active_day = p.day_of_week
        
        preferred_session = self._estimate_session_length()
        
        return HabitProfile(
            typical_start_hour=typical_start,
            typical_end_hour=typical_end,
            most_active_day=most_active_day,
            preferred_session_length=preferred_session,
            weekly_activity=weekly_activity,
            hourly_activity=hourly_activity,
        )
    
    def _estimate_session_length(self) -> int:
        """Estimate typical session length in minutes."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT session_id, 
                   MIN(timestamp) as start,
                   MAX(timestamp) as end
            FROM activity_log
            WHERE timestamp >= datetime('now', '-7 days')
            GROUP BY session_id
            HAVING COUNT(*) > 1
        """)
        
        sessions = cursor.fetchall()
        conn.close()
        
        if not sessions:
            return 30
        
        lengths = []
        for session in sessions:
            start = datetime.fromisoformat(session["start"])
            end = datetime.fromisoformat(session["end"])
            length = (end - start).total_seconds() / 60
            if 1 < length < 480:
                lengths.append(length)
        
        return int(sum(lengths) / len(lengths)) if lengths else 30
    
    def save_profile(self, name: str = "default"):
        """Save current habit profile."""
        profile = self.get_habit_profile()
        profile_data = asdict(profile)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO habit_profiles (profile_name, data, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        """, (name, json.dumps(profile_data)))
        
        conn.commit()
        conn.close()
    
    def load_profile(self, name: str = "default") -> Optional[HabitProfile]:
        """Load saved habit profile."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT data FROM habit_profiles WHERE profile_name = ?
        """, (name,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            data = json.loads(row[0])
            return HabitProfile(**data)
        
        return None
    
    def get_optimal_embedding_hours(self) -> List[int]:
        """Get optimal hours for embedding based on learned patterns."""
        hourly = self.learn_hourly_patterns()
        
        inactive_hours = [p.hour for p in hourly if not p.is_active]
        
        inactive_hours.sort()
        
        if len(inactive_hours) < 3:
            return [2, 3, 4, 5]
        
        return inactive_hours[:4]
    
    def get_current_activity_level(self) -> str:
        """Get current activity level based on time of day."""
        profile = self.get_habit_profile()
        current_hour = datetime.now().hour
        current_activity = profile.hourly_activity[current_hour]
        
        avg_activity = sum(profile.hourly_activity) / 24
        
        if current_activity > avg_activity * 1.5:
            return "high"
        elif current_activity > avg_activity * 0.5:
            return "normal"
        else:
            return "low"
    
    def suggest_scheduler_settings(self) -> Dict[str, Any]:
        """Suggest scheduler settings based on learned patterns."""
        profile = self.get_habit_profile()
        optimal_hours = self.get_optimal_embedding_hours()
        
        return {
            "mode": "idle_aware" if profile.weekly_activity else "scheduled",
            "idle_threshold_minutes": 30,
            "preferred_hours": optimal_hours,
            "batch_size": 50,
            "max_runtime_minutes": 60,
            "recommendation": f"Schedule embeddings between {optimal_hours[0]}:00 and {optimal_hours[-1]}:00 for minimal user impact" if optimal_hours else "Use idle-aware mode",
        }
    
    def get_session_stats(self, days: int = 7) -> Dict[str, Any]:
        """Get session statistics."""
        cutoff = datetime.now() - timedelta(days=days)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT COUNT(DISTINCT session_id) as total_sessions,
                   COUNT(*) as total_interactions
            FROM activity_log
            WHERE timestamp >= ?
        """, (cutoff.isoformat(),))
        
        stats = cursor.fetchone()
        conn.close()
        
        return {
            "period_days": days,
            "total_sessions": stats[0] if stats else 0,
            "total_interactions": stats[1] if stats else 0,
            "avg_interactions_per_session": round(stats[1] / stats[0], 1) if stats and stats[0] > 0 else 0,
        }


def learn_and_save():
    """CLI helper to learn and save habits."""
    learner = HabitLearner()
    learner.save_profile()
    print("Habit profile saved.")
    
    profile = learner.get_habit_profile()
    print(f"\nHabit Profile:")
    print(f"  Active hours: {profile.typical_start_hour}:00 - {profile.typical_end_hour}:00")
    print(f"  Most active day: {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][profile.most_active_day]}")
    print(f"  Avg session: {profile.preferred_session_length} min")
    print(f"  Optimal embedding hours: {learner.get_optimal_embedding_hours()}")
