"""
Dumclaw v2 - ContextVM Publisher
Publish workarounds to ContextVM marketplace
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime

from dumclaw.contextvm.client import CVMIClient, get_client
from dumclaw.memory import get_db, Workaround

@dataclass
class PublishResult:
    success: bool
    id: Optional[str] = None
    relay: Optional[str] = None
    message: str = ""
    error: Optional[str] = None

@dataclass
class PublishedWorkaround:
    id: str
    title: str
    category: str
    price_sats: int
    published_at: str
    relay: str
    nostr_event_id: Optional[str] = None

class WorkaroundPublisher:
    """
    Publish discovered workarounds to ContextVM marketplace.
    Uses NIP-17 gift wraps for privacy (only Dumclaw npub is shared).
    """
    
    def __init__(self, client: Optional[CVMIClient] = None):
        self.client = client or get_client()
        self._published_cache: Dict[str, PublishedWorkaround] = {}
    
    def is_available(self) -> bool:
        """Check if publishing is available."""
        return self.client is not None and self.client.is_available()
    
    def publish_from_workaround(
        self,
        workaround: Workaround,
        price_sats: int = 0
    ) -> PublishResult:
        """
        Publish a workaround from memory database.
        
        Args:
            workaround: Workaround object from memory DB
            price_sats: Price in sats (0 = free)
        
        Returns:
            PublishResult with ID if successful
        """
        if not self.is_available():
            return PublishResult(
                success=False,
                error="CVMI not available"
            )
        
        raw = self.client.publish_workaround(
            title=workaround.title,
            problem=workaround.problem,
            solution=workaround.solution,
            code_snippet=workaround.code_snippet,
            category=workaround.category,
            price_sats=price_sats
        )
        
        if "error" in raw:
            return PublishResult(
                success=False,
                error=raw["error"]
            )
        
        published = PublishedWorkaround(
            id=raw.get("id", ""),
            title=workaround.title,
            category=workaround.category,
            price_sats=price_sats,
            published_at=datetime.now().isoformat(),
            relay=self.client.config.relay,
            nostr_event_id=raw.get("event_id")
        )
        
        self._published_cache[published.id] = published
        self._mark_as_published(workaround.id, published.id, price_sats)
        
        return PublishResult(
            success=True,
            id=published.id,
            relay=published.relay,
            message=f"Published: {published.title}"
        )
    
    def publish_direct(
        self,
        title: str,
        problem: str,
        solution: str,
        code_snippet: str = "",
        category: str = "general",
        price_sats: int = 0
    ) -> PublishResult:
        """
        Publish a workaround directly without storing in DB first.
        
        Args:
            title: Workaround title
            problem: Problem description
            solution: Solution description
            code_snippet: Optional code example
            category: Category (general, code, system, etc.)
            price_sats: Price in sats (0 = free)
        
        Returns:
            PublishResult with ID if successful
        """
        if not self.is_available():
            return PublishResult(
                success=False,
                error="CVMI not available"
            )
        
        raw = self.client.publish_workaround(
            title=title,
            problem=problem,
            solution=solution,
            code_snippet=code_snippet,
            category=category,
            price_sats=price_sats
        )
        
        if "error" in raw:
            return PublishResult(
                success=False,
                error=raw["error"]
            )
        
        published = PublishedWorkaround(
            id=raw.get("id", ""),
            title=title,
            category=category,
            price_sats=price_sats,
            published_at=datetime.now().isoformat(),
            relay=self.client.config.relay,
            nostr_event_id=raw.get("event_id")
        )
        
        self._published_cache[published.id] = published
        
        return PublishResult(
            success=True,
            id=published.id,
            relay=published.relay,
            message=f"Published: {title}"
        )
    
    def publish_pending(
        self,
        min_rating: float = 4.0,
        min_uses: int = 3
    ) -> List[PublishResult]:
        """
        Publish all pending workarounds from local database.
        
        Selects workarounds that:
        - Have high success rating
        - Have been used multiple times
        - Haven't been published yet
        
        Args:
            min_rating: Minimum success rating to consider
            min_uses: Minimum times_used to consider
        
        Returns:
            List of PublishResults
        """
        if not self.is_available():
            return [PublishResult(success=False, error="CVMI not available")]
        
        db = get_db()
        all_workarounds = db.get_workarounds()
        
        pending = [
            w for w in all_workarounds
            if not w.published_to_cvm
            and w.success_rating >= min_rating
            and w.times_used >= min_uses
        ]
        
        results = []
        for workaround in pending:
            result = self.publish_from_workaround(workaround)
            results.append(result)
        
        return results
    
    def _mark_as_published(
        self,
        workaround_id: int,
        cvm_id: str,
        price_sats: int
    ):
        """Update local database to mark workaround as published."""
        try:
            db = get_db()
            conn = db._MemoryDB__get_connection() if hasattr(db, '_MemoryDB__get_connection') else None
            
            if conn is None:
                import sqlite3
                from dumclaw.config import Config
                cfg = Config.load()
                db_path = cfg.get_path("data") / "memory.db"
                conn = sqlite3.connect(db_path)
            
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE workarounds
                SET published_to_cvm = 1, price_sats = ?
                WHERE id = ?
            """, (price_sats, workaround_id))
            
            conn.commit()
            conn.close()
        except Exception:
            pass
    
    def get_published(self) -> List[PublishedWorkaround]:
        """Get list of published workarounds from cache."""
        return list(self._published_cache.values())
    
    def get_unpublished(self, min_rating: float = 3.0) -> List[Workaround]:
        """Get workarounds that could be published."""
        db = get_db()
        all_workarounds = db.get_workarounds()
        
        return [
            w for w in all_workarounds
            if not w.published_to_cvm and w.success_rating >= min_rating
        ]


def publish_workaround(
    title: str,
    problem: str,
    solution: str,
    price_sats: int = 0
) -> PublishResult:
    """Convenience function to publish a workaround."""
    publisher = WorkaroundPublisher()
    return publisher.publish_direct(
        title=title,
        problem=problem,
        solution=solution,
        price_sats=price_sats
    )
