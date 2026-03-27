"""
Dumclaw v2 - Skill Router
Intent + expression matching with fallback chain

Key principle: "AI is good but limited" - we must babysit the local LLM
by validating routing decisions and falling back when needed.
"""

import re
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

from dumclaw.skills.manifest import SkillManifest


class MatchConfidence(Enum):
    HIGH = "high"       # Direct keyword match
    MEDIUM = "medium"   # LLM intent match
    LOW = "low"         # Fuzzy match
    NONE = "none"       # No match found


@dataclass
class MatchResult:
    skill: Optional[SkillManifest] = None
    confidence: MatchConfidence = MatchConfidence.NONE
    method: str = ""  # "keyword", "llm_intent", "fuzzy", ""
    matched_triggers: List[str] = field(default_factory=list)
    extracted_params: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class RouteContext:
    user_message: str
    tier: str = "minimal"
    max_skills: int = 6
    skills: List[SkillManifest] = field(default_factory=list)


class SkillRouter:
    """
    Routes user messages to skills using intent + expression matching.
    
    Fallback chain:
    1. Keyword match (highest confidence) - direct trigger matching
    2. LLM intent match (medium confidence) - ask LLM for intent
    3. Fuzzy match (low confidence) - partial string matching
    4. Reject (no match) - ask user for clarification
    
    Since local LLM is limited, we prioritize keyword matching
    and use LLM only when keyword matching fails.
    """
    
    def __init__(self):
        self._skill_cache: Dict[str, List[SkillManifest]] = {}
        self._fallback_llm = None  # Will be set if LLM is available
    
    def set_fallback_llm(self, llm_client):
        """Set LLM client for fallback intent matching."""
        self._fallback_llm = llm_client
    
    def register_skills(self, skills: List[SkillManifest]):
        """Register skills for routing."""
        for skill in skills:
            self._skill_cache[skill.tier] = skills
    
    def route(self, context: RouteContext) -> MatchResult:
        """
        Route user message to appropriate skill.
        
        Process:
        1. Keyword match against all skill triggers
        2. If no match, try LLM intent (if available)
        3. If still no match, fuzzy match
        4. If no match, return no result (caller should ask user)
        """
        # Step 1: Keyword match
        result = self._keyword_match(context)
        if result.confidence != MatchConfidence.NONE:
            return result
        
        # Step 2: LLM intent fallback (if available)
        if self._fallback_llm:
            result = self._llm_intent_match(context)
            if result.confidence != MatchConfidence.NONE:
                return result
        
        # Step 3: Fuzzy match
        result = self._fuzzy_match(context)
        if result.confidence != MatchConfidence.NONE:
            return result
        
        # Step 4: No match
        return MatchResult(
            error=f"No skill matched for: {context.user_message[:50]}..."
        )
    
    def _keyword_match(self, context: RouteContext) -> MatchResult:
        """Match using keywords from skill triggers."""
        message_lower = context.user_message.lower()
        best_match: Optional[Tuple[SkillManifest, List[str]]] = None
        best_score = 0
        
        for skill in context.skills:
            for trigger in skill.triggers:
                trigger_lower = trigger.lower()
                
                # Exact substring match
                if trigger_lower in message_lower:
                    score = len(trigger_lower)  # Longer triggers = better match
                    if score > best_score:
                        best_score = score
                        best_match = (skill, [trigger])
        
        if best_match:
            skill, triggers = best_match
            return MatchResult(
                skill=skill,
                confidence=MatchConfidence.HIGH,
                method="keyword",
                matched_triggers=triggers
            )
        
        return MatchResult()
    
    def _llm_intent_match(self, context: RouteContext) -> MatchResult:
        """
        Use LLM to extract intent when keyword matching fails.
        
        Since local LLM is limited, we use a simple prompt
        that extracts: intent + key expressions.
        """
        if not self._fallback_llm:
            return MatchResult()
        
        # Build prompt for intent extraction
        skill_names = [s.name for s in context.skills]
        trigger_lists = [f"- {s.name}: {', '.join(s.triggers)}" for s in context.skills]
        
        prompt = f"""User message: "{context.user_message}"

Available skills and their triggers:
{chr(10).join(trigger_lists)}

Task: Extract the user's intent.
Return JSON with:
- "skill": name of matching skill (or null if none)
- "expressions": key phrases detected
- "params": any parameters mentioned

If no skill matches, return {{"skill": null}}"""

        try:
            response = self._fallback_llm.generate(prompt)
            
            # Parse LLM response (simplified - in production use structured output)
            import json
            for line in response.split('\n'):
                if line.strip().startswith('{') or line.strip().startswith('"'):
                    try:
                        data = json.loads(line)
                        skill_name = data.get("skill")
                        if skill_name:
                            for skill in context.skills:
                                if skill.name == skill_name:
                                    return MatchResult(
                                        skill=skill,
                                        confidence=MatchConfidence.MEDIUM,
                                        method="llm_intent",
                                        matched_triggers=data.get("expressions", []),
                                        extracted_params=data.get("params", {})
                                    )
                    except json.JSONDecodeError:
                        continue
            
            # Try simple pattern matching on response
            for skill in context.skills:
                if skill.name in response.lower():
                    return MatchResult(
                        skill=skill,
                        confidence=MatchConfidence.MEDIUM,
                        method="llm_intent"
                    )
        
        except Exception as e:
            # LLM fallback failed - that's ok, we have more options
            pass
        
        return MatchResult()
    
    def _fuzzy_match(self, context: RouteContext) -> MatchResult:
        """
        Fuzzy matching as last resort before rejection.
        
        Uses simple word overlap scoring.
        """
        words = set(context.user_message.lower().split())
        best_match: Optional[Tuple[SkillManifest, float]] = None
        best_score = 0.0
        
        for skill in context.skills:
            # Build trigger words
            trigger_words = set()
            for trigger in skill.triggers:
                trigger_words.update(trigger.lower().split())
            
            # Calculate overlap
            overlap = words & trigger_words
            if overlap:
                score = len(overlap) / len(trigger_words)  # Jaccard-like
                if score > best_score and score > 0.3:  # Threshold
                    best_score = score
                    best_match = (skill, score)
        
        if best_match:
            skill, score = best_match
            return MatchResult(
                skill=skill,
                confidence=MatchConfidence.LOW,
                method="fuzzy",
                matched_triggers=[f"score:{score:.2f}"]
            )
        
        return MatchResult()
    
    def validate_route(self, result: MatchResult, context: RouteContext) -> MatchResult:
        """
        Validate routing result - LLM babysitting.
        
        Since we assume LLM is good but limited, we validate:
        1. Skill exists and is loaded
        2. Skill is appropriate for current tier
        3. Confidence is acceptable
        """
        if not result.skill:
            return result
        
        # Check if skill is for this tier
        if result.skill.tier != "any" and result.skill.tier != context.tier:
            result.error = f"Skill {result.skill.name} requires {result.skill.tier} tier"
            result.skill = None
            return result
        
        # Check confidence threshold
        if result.confidence == MatchConfidence.NONE:
            result.error = "No matching skill found"
        
        return result
    
    def suggest_fallback(self, context: RouteContext) -> str:
        """Suggest what user might mean when no match found."""
        suggestions = []
        
        # Build list of available skill names
        for skill in context.skills[:5]:
            triggers = ", ".join(skill.triggers[:3])
            suggestions.append(f'  - "{triggers}" → {skill.name}')
        
        if suggestions:
            return "No matching skill found. Try:\n" + "\n".join(suggestions)
        
        return "No skills available. Install some skills first."


def create_router(skills: List[SkillManifest] = None) -> SkillRouter:
    """Create a skill router with optional skills."""
    router = SkillRouter()
    if skills:
        router.register_skills(skills)
    return router
