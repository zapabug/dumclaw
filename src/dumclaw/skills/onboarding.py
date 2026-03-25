"""
Dumclaw v2 - Skill Onboarding
Admin-level setup flow for skills

This is the framework that:
1. On initial setup, asks user for required info
2. Sets up skills with proper permissions
3. Enables cloud delegation when needed
4. Handles the "what does this skill need" flow
"""

from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass
from enum import Enum

from dumclaw.skills.wrapper import (
    SkillWrapper,
    WrapperRegistry,
    PermissionType,
    Requirement,
    create_dm_wrapper,
    create_contacts_wrapper,
)


class OnboardingStep(Enum):
    """Steps in the onboarding flow."""
    INITIAL = "initial"
    ADMIN_NPUB = "admin_npub"
    CONTACTS = "contacts"
    CLOUD = "cloud"
    PERMISSIONS = "permissions"
    COMPLETE = "complete"


@dataclass
class OnboardingPrompt:
    """A prompt to show the user during onboarding."""
    step: OnboardingStep
    skill: Optional[str]
    question: str
    input_type: str  # "text", "confirm", "select"
    options: Optional[List[str]] = None
    store_as: Optional[str] = None
    required: bool = True


@dataclass
class OnboardingResult:
    """Result of an onboarding flow."""
    success: bool
    completed_steps: List[OnboardingStep]
    skipped_steps: List[OnboardingStep]
    data: Dict[str, Any]
    errors: List[str]


class SkillOnboarding:
    """
    Handles skill setup and onboarding.
    
    This is the framework that walks users through setting up Dumclaw.
    The admin LLM uses this to know what to ask the user.
    """
    
    def __init__(self, registry: Optional[WrapperRegistry] = None):
        self.registry = registry or WrapperRegistry()
        self.steps_completed: List[OnboardingStep] = []
        self.data: Dict[str, Any] = {}
    
    def get_initial_prompts(self) -> List[OnboardingPrompt]:
        """
        Get the initial setup prompts.
        
        These are shown when Dumclaw is first set up.
        """
        prompts = []
        
        # Step 1: Admin npub
        prompts.append(OnboardingPrompt(
            step=OnboardingStep.ADMIN_NPUB,
            skill=None,
            question="What is your Nostr public key (npub)?",
            input_type="text",
            store_as="admin_npub",
            required=True
        ))
        
        # Step 2: Contacts access
        prompts.append(OnboardingPrompt(
            step=OnboardingStep.CONTACTS,
            skill="dm",
            question="Should I fetch your Nostr contacts for DM functionality?",
            input_type="confirm",
            store_as="fetch_contacts",
            required=False
        ))
        
        # Step 3: Cloud access
        prompts.append(OnboardingPrompt(
            step=OnboardingStep.CLOUD,
            skill=None,
            question="Enable cloud LLM for complex tasks? (Not recommended - less private)",
            input_type="confirm",
            store_as="enable_cloud",
            required=False
        ))
        
        return prompts
    
    def process_response(self, prompt: OnboardingPrompt, response: Any) -> bool:
        """
        Process a user's response to a prompt.
        
        Returns True if the response was valid and stored.
        """
        if prompt.store_as:
            self.data[prompt.store_as] = response
        
        if prompt.step not in self.steps_completed:
            self.steps_completed.append(prompt.step)
        
        return True
    
    def setup_skills(self) -> OnboardingResult:
        """
        Set up all skills based on collected data.
        
        Returns the result of the setup.
        """
        errors = []
        completed = []
        skipped = []
        
        # Set up DM skill
        try:
            admin_npub = self.data.get("admin_npub")
            
            if admin_npub:
                dm_wrapper = create_dm_wrapper(admin_npub)
                self.registry.register(dm_wrapper.skill)
                
                # Update wrapper with data
                wrapper = self.registry.get("dm")
                if wrapper:
                    wrapper.set_data("admin_npub", admin_npub)
                    
                    # Handle contacts
                    if self.data.get("fetch_contacts"):
                        wrapper.grant_permission(PermissionType.CONTACTS)
                        # TODO: Trigger contacts skill to fetch
                    
                    # Handle cloud
                    if self.data.get("enable_cloud"):
                        wrapper.grant_permission(PermissionType.CLOUD)
                    
                    wrapper.setup_complete = True
                    completed.append(OnboardingStep.ADMIN_NPUB)
                    completed.append(OnboardingStep.CONTACTS)
            else:
                errors.append("No admin npub provided")
                skipped.append(OnboardingStep.ADMIN_NPUB)
        except Exception as e:
            errors.append(f"DM setup failed: {e}")
        
        # Set up Contacts skill
        if self.data.get("fetch_contacts") and admin_npub:
            try:
                contacts_wrapper = create_contacts_wrapper()
                self.registry.register(contacts_wrapper.skill)
                
                wrapper = self.registry.get("contacts")
                if wrapper:
                    wrapper.set_data("admin_npub", admin_npub)
                    wrapper.grant_permission(PermissionType.NOSTR)
                    wrapper.setup_complete = True
            except Exception as e:
                errors.append(f"Contacts setup failed: {e}")
        
        # Handle cloud setup
        if self.data.get("enable_cloud"):
            completed.append(OnboardingStep.CLOUD)
        
        # Save registry
        self.registry._save()
        
        return OnboardingResult(
            success=len(errors) == 0,
            completed_steps=completed,
            skipped_steps=skipped,
            data=self.data,
            errors=errors
        )
    
    def get_skill_setup_status(self) -> Dict[str, Any]:
        """Get status of all skill setups."""
        status = {
            "total": len(self.registry.list_all()),
            "ready": len(self.registry.list_ready()),
            "needs_setup": len(self.registry.list_needs_setup()),
            "skills": {}
        }
        
        for wrapper in self.registry.list_all():
            can_exec, missing = wrapper.can_execute()
            status["skills"][wrapper.skill.name] = {
                "enabled": wrapper.enabled,
                "setup_complete": wrapper.setup_complete,
                "can_execute": can_exec,
                "missing": missing,
                "use_count": wrapper.use_count
            }
        
        return status
    
    def get_next_prompt(self) -> Optional[OnboardingPrompt]:
        """Get the next prompt in the onboarding flow."""
        if OnboardingStep.ADMIN_NPUB not in self.steps_completed:
            return OnboardingPrompt(
                step=OnboardingStep.ADMIN_NPUB,
                skill=None,
                question="What is your Nostr public key (npub)?",
                input_type="text",
                store_as="admin_npub",
                required=True
            )
        
        if OnboardingStep.CONTACTS not in self.steps_completed:
            return OnboardingPrompt(
                step=OnboardingStep.CONTACTS,
                skill="dm",
                question="Should I fetch your Nostr contacts for DM functionality?",
                input_type="confirm",
                store_as="fetch_contacts",
                required=False
            )
        
        if OnboardingStep.CLOUD not in self.steps_completed:
            return OnboardingPrompt(
                step=OnboardingStep.CLOUD,
                skill=None,
                question="Enable cloud LLM for complex tasks?",
                input_type="confirm",
                store_as="enable_cloud",
                required=False
            )
        
        return None  # All prompts completed


def run_onboarding() -> OnboardingResult:
    """Run the full onboarding flow."""
    onboarding = SkillOnboarding()
    
    # Get and process prompts
    prompts = onboarding.get_initial_prompts()
    
    for prompt in prompts:
        # In real usage, this would be shown to the user
        # For now, we expect data to be pre-populated
        pass
    
    # Set up skills
    return onboarding.setup_skills()


if __name__ == "__main__":
    # Test
    onboarding = SkillOnboarding()
    
    print("=== Initial Prompts ===")
    for prompt in onboarding.get_initial_prompts():
        print(f"- {prompt.step.value}: {prompt.question}")
    
    print()
    
    print("=== Simulate responses ===")
    onboarding.data = {
        "admin_npub": "npub1test123",
        "fetch_contacts": True,
        "enable_cloud": False
    }
    
    result = onboarding.setup_skills()
    print(f"Success: {result.success}")
    print(f"Completed: {[s.value for s in result.completed_steps]}")
    print(f"Errors: {result.errors}")
