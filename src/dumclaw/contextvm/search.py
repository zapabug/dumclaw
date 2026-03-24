"""
Dumclaw v2 - ContextVM Search
Marketplace search and discovery
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from dumclaw.contextvm.client import CVMIClient, get_client

class Category(Enum):
    GENERAL = "general"
    CODE = "code"
    SYSTEM = "system"
    NETWORK = "network"
    DATA = "data"
    AI = "ai"
    SECURITY = "security"
    AUTOMATION = "automation"
    OTHER = "other"

@dataclass
class WorkaroundMatch:
    id: str
    title: str
    problem: str
    solution: str
    code_snippet: str
    category: str
    price_sats: int
    author_npub: str
    success_rating: float
    downloads: int
    created_at: str
    tags: List[str]

@dataclass
class SkillMatch:
    id: str
    name: str
    description: str
    version: str
    author: str
    category: str
    price_sats: int
    rating: float
    installs: int

@dataclass
class SearchResult:
    query: str
    total_results: int
    workarounds: List[WorkaroundMatch]
    skills: List[SkillMatch]
    page: int
    total_pages: int

class MarketplaceSearcher:
    """
    Search ContextVM marketplace for workarounds and skills.
    """
    
    CATEGORY_MAP = {
        "general": Category.GENERAL,
        "code": Category.CODE,
        "programming": Category.CODE,
        "system": Category.SYSTEM,
        "sysadmin": Category.SYSTEM,
        "network": Category.NETWORK,
        "networking": Category.NETWORK,
        "data": Category.DATA,
        "database": Category.DATA,
        "ai": Category.AI,
        "ml": Category.AI,
        "security": Category.SECURITY,
        "sec": Category.SECURITY,
        "automation": Category.AUTOMATION,
        "auto": Category.AUTOMATION,
    }
    
    def __init__(self, client: Optional[CVMIClient] = None):
        self.client = client or get_client()
        self._last_results: Optional[SearchResult] = None
    
    def is_available(self) -> bool:
        """Check if marketplace search is available."""
        return self.client is not None and self.client.is_available()
    
    def search_workarounds(
        self,
        query: str,
        category: Optional[str] = None,
        max_price: Optional[int] = None,
        min_rating: float = 0.0,
        limit: int = 10
    ) -> List[WorkaroundMatch]:
        """
        Search for workarounds matching query.
        
        Args:
            query: Search query
            category: Optional category filter
            max_price: Maximum price in sats (0 = free only)
            min_rating: Minimum success rating (0-5)
            limit: Maximum results
        
        Returns:
            List of matching workarounds
        """
        if not self.is_available():
            return []
        
        raw_results = self.client.search(query, category=category, limit=limit)
        
        if "error" in raw_results:
            return []
        
        workarounds = self._parse_workaround_results(raw_results)
        
        if max_price is not None:
            workarounds = [w for w in workarounds if w.price_sats <= max_price]
        
        if min_rating > 0:
            workarounds = [w for w in workarounds if w.success_rating >= min_rating]
        
        return workarounds
    
    def search_skills(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 10
    ) -> List[SkillMatch]:
        """Search for skills matching query."""
        if not self.is_available():
            return []
        
        raw_results = self.client.list_skills(category=category)
        
        if "error" in raw_results:
            return []
        
        return self._parse_skill_results(raw_results)
    
    def search_all(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 10
    ) -> SearchResult:
        """
        Search both workarounds and skills.
        
        Returns:
            Combined search result
        """
        workarounds = self.search_workarounds(query, category, limit=limit)
        skills = self.search_skills(query, category, limit=limit)
        
        total = len(workarounds) + len(skills)
        
        self._last_results = SearchResult(
            query=query,
            total_results=total,
            workarounds=workarounds,
            skills=skills,
            page=1,
            total_pages=1
        )
        
        return self._last_results
    
    def get_workaround(self, id: str) -> Optional[WorkaroundMatch]:
        """Get detailed workaround by ID."""
        if not self.is_available():
            return None
        
        raw = self.client.get_workaround(id)
        
        if "error" in raw:
            return None
        
        return self._parse_single_workaround(raw)
    
    def get_free_workarounds(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 5
    ) -> List[WorkaroundMatch]:
        """Get free workarounds only."""
        return self.search_workarounds(
            query,
            category=category,
            max_price=0,
            limit=limit
        )
    
    def get_trending_workarounds(
        self,
        category: Optional[str] = None,
        limit: int = 10
    ) -> List[WorkaroundMatch]:
        """Get trending/popular workarounds."""
        return self.search_workarounds(
            "trending",
            category=category,
            min_rating=4.0,
            limit=limit
        )
    
    def get_recent_workarounds(
        self,
        category: Optional[str] = None,
        limit: int = 10
    ) -> List[WorkaroundMatch]:
        """Get recently published workarounds."""
        return self.search_workarounds(
            "recent",
            category=category,
            limit=limit
        )
    
    def _parse_workaround_results(self, raw: Dict) -> List[WorkaroundMatch]:
        """Parse raw CVMI results into WorkaroundMatch objects."""
        results = raw.get("results", raw.get("workarounds", []))
        
        matches = []
        for item in results:
            try:
                match = WorkaroundMatch(
                    id=item.get("id", ""),
                    title=item.get("title", ""),
                    problem=item.get("problem", ""),
                    solution=item.get("solution", ""),
                    code_snippet=item.get("code", item.get("code_snippet", "")),
                    category=item.get("category", "general"),
                    price_sats=item.get("price", item.get("price_sats", 0)),
                    author_npub=item.get("author", item.get("npub", "")),
                    success_rating=item.get("rating", item.get("success_rating", 0.0)),
                    downloads=item.get("downloads", item.get("times_used", 0)),
                    created_at=item.get("created_at", item.get("timestamp", "")),
                    tags=item.get("tags", []),
                )
                matches.append(match)
            except Exception:
                continue
        
        return matches
    
    def _parse_single_workaround(self, raw: Dict) -> Optional[WorkaroundMatch]:
        """Parse single workaround detail."""
        if not raw.get("id"):
            return None
        
        return WorkaroundMatch(
            id=raw.get("id", ""),
            title=raw.get("title", ""),
            problem=raw.get("problem", ""),
            solution=raw.get("solution", ""),
            code_snippet=raw.get("code", raw.get("code_snippet", "")),
            category=raw.get("category", "general"),
            price_sats=raw.get("price", raw.get("price_sats", 0)),
            author_npub=raw.get("author", raw.get("npub", "")),
            success_rating=raw.get("rating", raw.get("success_rating", 0.0)),
            downloads=raw.get("downloads", raw.get("times_used", 0)),
            created_at=raw.get("created_at", raw.get("timestamp", "")),
            tags=raw.get("tags", []),
        )
    
    def _parse_skill_results(self, raw: Dict) -> List[SkillMatch]:
        """Parse raw CVMI skill results."""
        results = raw.get("results", raw.get("skills", []))
        
        matches = []
        for item in results:
            try:
                match = SkillMatch(
                    id=item.get("id", ""),
                    name=item.get("name", ""),
                    description=item.get("description", ""),
                    version=item.get("version", "1.0.0"),
                    author=item.get("author", ""),
                    category=item.get("category", "general"),
                    price_sats=item.get("price", item.get("price_sats", 0)),
                    rating=item.get("rating", 0.0),
                    installs=item.get("installs", 0),
                )
                matches.append(match)
            except Exception:
                continue
        
        return matches
    
    def get_categories(self) -> List[str]:
        """Get available marketplace categories."""
        if not self.is_available():
            return [c.value for c in Category]
        
        raw = self.client.list_categories()
        
        if "error" in raw:
            return [c.value for c in Category]
        
        return raw.get("categories", [c.value for c in Category])


def search_marketplace(
    query: str,
    category: Optional[str] = None,
    free_only: bool = False
) -> SearchResult:
    """Convenience function for marketplace search."""
    searcher = MarketplaceSearcher()
    
    if free_only:
        workarounds = searcher.get_free_workarounds(query, category)
        skills = searcher.search_skills(query, category)
        
        return SearchResult(
            query=query,
            total_results=len(workarounds) + len(skills),
            workarounds=workarounds,
            skills=skills,
            page=1,
            total_pages=1
        )
    
    return searcher.search_all(query, category)
