from tools.skills.runtime.executor import run_skill
from tools.skills.runtime.registry import discover_skills, load_skill_entrypoint

def execute_skill(skill_name, **kwargs):
    """
    Execute a skill by name with compatibility wrapper.
    
    Parameters:
    - skill_name: str - name of the skill to execute
    - message: str - direct input to pass to the skill
    - message_hint: str - hint to generate persona response before execution
    
    Returns:
    - str - skill response
    """
    skills = discover_skills()
    skill_entry = skills.get(skill_name)
    
    if not skill_entry:
        return f"Skill '{skill_name}' not found."
    
    skill_func = load_skill_entrypoint(skill_entry)
    if not skill_func:
        return f"Skill '{skill_name}' could not be loaded."
    
    return run_skill(skill_func, **kwargs)