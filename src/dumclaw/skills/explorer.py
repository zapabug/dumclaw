"""
Dumclaw v2 - Skills Explorer
CVMI marketplace skill discovery and browsing
"""

import json
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import urllib.request
import urllib.error

from dumclaw.contextvm import MarketplaceSearcher, SkillMatch, Category

@dataclass
class SkillListing:
    id: str
    name: str
    description: str
    version: str
    author: str
    author_npub: str
    category: str
    tier: str
    rating: float
    downloads: int
    price_sats: int
    tags: List[str]
    updated_at: str
    manifest_url: Optional[str] = None

@dataclass
class SkillPreview:
    listing: SkillListing
    manifest: Dict
    actions: List[str]
    dependencies: List[str]
    tier_required: str

@dataclass
class ExplorerResult:
    query: str
    total: int
    listings: List[SkillListing]
    page: int
    per_page: int

class SkillsExplorer:
    """
    Explore and discover skills from ContextVM marketplace.
    Supports browsing, searching, and previewing skills.
    """
    
    MARKETPLACE_RELAYS = [
        "wss://relay.contextvm.org",
        "wss://relay2.contextvm.org",
    ]
    
    MANIFEST_CACHE_DIR = Path.home() / ".dumclaw" / "skill_cache"
    
    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or self.MANIFEST_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self._searcher = MarketplaceSearcher()
        self._cache: Dict[str, SkillListing] = {}
    
    def is_marketplace_available(self) -> bool:
        """Check if marketplace is accessible."""
        return self._searcher.is_available()
    
    def browse(
        self,
        category: Optional[str] = None,
        tier: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> ExplorerResult:
        """
        Browse available skills.
        
        Args:
            category: Filter by category
            tier: Filter by tier requirement
            page: Page number
            per_page: Results per page
        
        Returns:
            ExplorerResult with skill listings
        """
        if not self.is_marketplace_available():
            return ExplorerResult(
                query="",
                total=0,
                listings=[],
                page=page,
                per_page=per_page
            )
        
        raw_results = self._searcher.client.list_skills(category=category)
        
        if "error" in raw_results:
            return ExplorerResult(
                query="",
                total=0,
                listings=[],
                page=page,
                per_page=per_page
            )
        
        listings = self._parse_listings(raw_results)
        
        if tier:
            listings = [l for l in listings if l.tier == tier or l.tier == "any"]
        
        start = (page - 1) * per_page
        end = start + per_page
        paginated = listings[start:end]
        
        return ExplorerResult(
            query="",
            total=len(listings),
            listings=paginated,
            page=page,
            per_page=per_page
        )
    
    def search(
        self,
        query: str,
        category: Optional[str] = None,
        tier: Optional[str] = None,
        max_price: Optional[int] = None,
        limit: int = 20
    ) -> ExplorerResult:
        """
        Search for skills by query.
        
        Args:
            query: Search query
            category: Filter by category
            tier: Filter by tier requirement
            max_price: Maximum price in sats
            limit: Maximum results
        
        Returns:
            ExplorerResult with matching listings
        """
        if not self.is_marketplace_available():
            return ExplorerResult(
                query=query,
                total=0,
                listings=[],
                page=1,
                per_page=limit
            )
        
        raw_results = self._searcher.client.list_skills(category=category)
        
        if "error" in raw_results:
            return ExplorerResult(
                query=query,
                total=0,
                listings=[],
                page=1,
                per_page=limit
            )
        
        listings = self._parse_listings(raw_results)
        
        query_lower = query.lower()
        listings = [
            l for l in listings
            if query_lower in l.name.lower()
            or query_lower in l.description.lower()
            or any(query_lower in tag.lower() for tag in l.tags)
        ]
        
        if tier:
            listings = [l for l in listings if l.tier == tier or l.tier == "any"]
        
        if max_price is not None:
            listings = [l for l in listings if l.price_sats <= max_price]
        
        listings = listings[:limit]
        
        return ExplorerResult(
            query=query,
            total=len(listings),
            listings=listings,
            page=1,
            per_page=limit
        )
    
    def get_listing(self, skill_id: str) -> Optional[SkillListing]:
        """Get a skill listing by ID."""
        if skill_id in self._cache:
            return self._cache[skill_id]
        
        if self.is_marketplace_available():
            raw = self._searcher.client.list_skills()
            if "error" not in raw:
                listings = self._parse_listings(raw)
                for listing in listings:
                    self._cache[listing.id] = listing
                    if listing.id == skill_id:
                        return listing
        
        return self._cache.get(skill_id)
    
    def preview_skill(self, skill_id: str) -> Optional[SkillPreview]:
        """
        Get detailed preview of a skill including manifest.
        
        Args:
            skill_id: Skill ID
        
        Returns:
            SkillPreview with full details, or None if unavailable
        """
        listing = self.get_listing(skill_id)
        if not listing:
            return None
        
        manifest = self._fetch_manifest(listing.manifest_url) if listing.manifest_url else {}
        
        actions = [a.get("name") for a in manifest.get("actions", [])]
        dependencies = [d.get("name") for d in manifest.get("dependencies", [])]
        
        return SkillPreview(
            listing=listing,
            manifest=manifest,
            actions=actions,
            dependencies=dependencies,
            tier_required=listing.tier
        )
    
    def _fetch_manifest(self, url: str) -> Dict:
        """Fetch manifest from URL."""
        if not url:
            return {}
        
        cache_file = self.cache_dir / f"{hash(url)}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file) as f:
                    return json.load(f)
            except:
                pass
        
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read())
                
                with open(cache_file, "w") as f:
                    json.dump(data, f)
                
                return data
        except:
            return {}
    
    def _parse_listings(self, raw: Dict) -> List[SkillListing]:
        """Parse raw CVMI results into SkillListing objects."""
        results = raw.get("results", raw.get("skills", []))
        
        listings = []
        for item in results:
            try:
                listing = SkillListing(
                    id=item.get("id", ""),
                    name=item.get("name", ""),
                    description=item.get("description", ""),
                    version=item.get("version", "1.0.0"),
                    author=item.get("author", {}).get("name", "Unknown"),
                    author_npub=item.get("author", {}).get("npub", ""),
                    category=item.get("category", "general"),
                    tier=item.get("tier", "any"),
                    rating=item.get("rating", 0.0),
                    downloads=item.get("installs", item.get("downloads", 0)),
                    price_sats=item.get("price", item.get("price_sats", 0)),
                    tags=item.get("tags", []),
                    updated_at=item.get("updated_at", item.get("created_at", "")),
                    manifest_url=item.get("manifest_url"),
                )
                listings.append(listing)
                self._cache[listing.id] = listing
            except Exception:
                continue
        
        return listings
    
    def get_categories(self) -> List[Dict[str, str]]:
        """Get available skill categories with counts."""
        if not self.is_marketplace_available():
            return [{"id": c.value, "name": c.value.capitalize()} for c in Category]
        
        raw = self._searcher.client.list_categories()
        
        if "error" in raw:
            return [{"id": c.value, "name": c.value.capitalize()} for c in Category]
        
        categories = raw.get("categories", [])
        
        return [
            {"id": c if isinstance(c, str) else c.get("id", "unknown"),
             "name": c if isinstance(c, str) else c.get("name", "Unknown")}
            for c in categories
        ]
    
    def get_free_skills(self, limit: int = 10) -> List[SkillListing]:
        """Get free skills."""
        result = self.search("", max_price=0, limit=limit)
        return result.listings
    
    def get_trending_skills(self, limit: int = 10) -> List[SkillListing]:
        """Get trending/popular skills."""
        result = self.browse(per_page=limit)
        
        trending = sorted(result.listings, key=lambda x: x.downloads, reverse=True)
        return trending[:limit]
    
    def get_new_skills(self, limit: int = 10) -> List[SkillListing]:
        """Get recently added skills."""
        result = self.browse(per_page=limit)
        
        return result.listings[:limit]
    
    def clear_cache(self):
        """Clear manifest cache."""
        for f in self.cache_dir.glob("*.json"):
            f.unlink()
        self._cache.clear()


def explore_skills(
    query: Optional[str] = None,
    category: Optional[str] = None,
    free_only: bool = False
) -> ExplorerResult:
    """Convenience function for skill exploration."""
    explorer = SkillsExplorer()
    
    if query:
        result = explorer.search(query, category=category)
        if free_only:
            result.listings = [l for l in result.listings if l.price_sats == 0]
        return result
    
    return explorer.browse(category=category)
