"""
Session Temp Storage - Unencrypted During Session

Temp files exist only during a session:
- Unencrypted for fast access
- Cleared after embedding
- Embedder NEVER touches permanent raw
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TempEntry:
    id: str
    role: str
    content: str
    file_path: Path


class SessionTemp:
    """Session-scoped temp storage. CLEARED AFTER EMBEDDING."""

    def __init__(self, data_dir: str = ".dumclaw/memories/temp"):
        self.temp_dir = Path(data_dir)
        self.session_id: str | None = None
        self._counter: int = 0

    def start_session(self, session_id: str) -> str:
        """Start a new session. Creates fresh temp directory. Returns session_id."""
        self.session_id = session_id
        self._counter = 0
        self._cleanup()
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        return session_id

    def _cleanup(self) -> None:
        """Remove all temp files. Called after embedding."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def store(self, role: str, content: str) -> TempEntry:
        """Store content in temp file. Unencrypted."""
        if not self.session_id:
            raise ValueError("No active session. Call start_session() first.")

        self._counter += 1
        entry_id = f"temp_{self._counter}_{int(self._now() * 1000000)}"
        file_path = self.temp_dir / f"{entry_id}.txt"

        full_content = f"[{role.upper()}]\n{content}\n"
        file_path.write_text(full_content)

        return TempEntry(
            id=entry_id,
            role=role,
            content=full_content,
            file_path=file_path,
        )

    def store_batch(self, entries: list[tuple[str, str]]) -> list[TempEntry]:
        """Store multiple entries."""
        return [self.store(role, content) for role, content in entries]

    def iter_entries(self) -> Iterator[TempEntry]:
        """Iterate all temp files."""
        if not self.temp_dir.exists():
            return

        for file_path in sorted(self.temp_dir.glob("*.txt")):
            try:
                content = file_path.read_text()
                lines = content.strip().split("\n")
                role = lines[0].strip("[]").lower() if lines else "unknown"
                entry_content = "\n".join(lines[1:]) if len(lines) > 1 else ""
                yield TempEntry(
                    id=file_path.stem,
                    role=role,
                    content=entry_content,
                    file_path=file_path,
                )
            except Exception:
                continue

    def get_all_content(self) -> str:
        """Get all temp content concatenated for embedding."""
        parts = []
        for entry in self.iter_entries():
            parts.append(entry.content.strip())
        return "\n\n".join(parts)

    def get_file_paths(self) -> list[Path]:
        """Get list of file paths for embedding."""
        return list(self.temp_dir.glob("*.txt"))

    def finalize(self) -> None:
        """Finalize session - clear all temp files."""
        self._cleanup()
        self.session_id = None

    def _now(self) -> float:
        import time

        return time.time()


_session_temp: SessionTemp | None = None


def get_session_temp(data_dir: str = ".dumclaw/memories/temp") -> SessionTemp:
    global _session_temp
    if _session_temp is None:
        _session_temp = SessionTemp(data_dir)
    return _session_temp
