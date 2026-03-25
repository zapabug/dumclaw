"""
Dumclaw v2 - Orchestrator
Multi-call orchestration for small models (<7B)
Breaks complex tasks into executable steps
"""

import json
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from dumclaw.llm import OllamaClient, GenerationRequest
from dumclaw.runtime.tier import ModelDetector, TIER_MINIMAL

@dataclass
class TaskStep:
    id: str
    action: str
    params: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    status: str = "pending"
    result: Any = None
    error: Optional[str] = None
    executed_at: Optional[datetime] = None

@dataclass
class ExecutionPlan:
    task_id: str
    original_query: str
    steps: List[TaskStep]
    status: str = "planning"
    created_at: datetime = field(default_factory=datetime.now)

@dataclass 
class OrchestratorConfig:
    max_steps: int = 10
    max_retries: int = 2
    timeout_per_step: int = 30
    enable_reflection: bool = True
    max_reflection_rounds: int = 2

class StepRegistry:
    """Registry of available actions/steps."""
    
    def __init__(self):
        self._actions: Dict[str, Callable] = {}
        self._schemas: Dict[str, Dict] = {}
    
    def register(self, name: str, handler: Callable, schema: Dict[str, Any]):
        """Register an action with its handler and schema."""
        self._actions[name] = handler
        self._schemas[name] = schema
    
    def get_handler(self, name: str) -> Optional[Callable]:
        return self._actions.get(name)
    
    def get_schema(self, name: str) -> Optional[Dict]:
        return self._schemas.get(name)
    
    def list_actions(self) -> List[str]:
        return list(self._actions.keys())
    
    def get_action_schemas(self) -> Dict[str, Dict]:
        return self._schemas.copy()

class IntentDecomposer:
    """Decomposes user queries into executable steps."""
    
    SYSTEM_PROMPT = """You are an intent decomposition system. Break down user requests into clear executable steps.

Available actions:
{action_schemas}

Rules:
1. Each step should be atomic and accomplish one thing
2. Include all required parameters for each action
3. Steps that depend on others should list dependencies
4. Keep steps simple enough for a small model to handle
5. If a task can't be broken down, use a single step

Respond with JSON only:
{{
  "task_id": "unique_id",
  "summary": "what this task accomplishes",
  "steps": [
    {{
      "id": "step_1",
      "action": "action_name",
      "params": {{"param1": "value1"}},
      "dependencies": []
    }},
    {{
      "id": "step_2", 
      "action": "action_name",
      "params": {{"param1": "value1"}},
      "dependencies": ["step_1"]
    }}
  ]
}}"""

    def __init__(self, llm_client: OllamaClient, model: str):
        self.llm = llm_client
        self.model = model
    
    def decompose(self, query: str, available_actions: Dict[str, Dict]) -> ExecutionPlan:
        """Break down a query into steps."""
        action_schemas = json.dumps(available_actions, indent=2)
        
        prompt = self.SYSTEM_PROMPT.format(action_schemas=action_schemas)
        full_prompt = f"{prompt}\n\nUser request: {query}"
        
        request = GenerationRequest(
            model=self.model,
            prompt=full_prompt,
            temperature=0.1,
            max_tokens=512,
            stream=False
        )
        
        try:
            response = self.llm.generate(request)
            plan_data = json.loads(response.response)
            
            steps = [
                TaskStep(
                    id=step["id"],
                    action=step["action"],
                    params=step.get("params", {}),
                    dependencies=step.get("dependencies", [])
                )
                for step in plan_data.get("steps", [])
            ]
            
            return ExecutionPlan(
                task_id=plan_data.get("task_id", "unknown"),
                original_query=query,
                steps=steps
            )
        except (json.JSONDecodeError, KeyError) as e:
            return ExecutionPlan(
                task_id="fallback",
                original_query=query,
                steps=[TaskStep(
                    id="fallback_step",
                    action="respond",
                    params={"message": query}
                )]
            )

class StepExecutor:
    """Executes steps with dependency management."""
    
    def __init__(self, registry: StepRegistry, max_retries: int = 2):
        self.registry = registry
        self.max_retries = max_retries
    
    def execute_plan(self, plan: ExecutionPlan) -> ExecutionPlan:
        """Execute all steps in a plan respecting dependencies."""
        completed = set()
        failed = set()
        
        while len(completed) < len(plan.steps) and len(failed) < 3:
            made_progress = False
            
            for step in plan.steps:
                if step.id in completed or step.id in failed:
                    continue
                
                deps_met = all(d in completed for d in step.dependencies)
                
                if deps_met:
                    result = self._execute_step(step)
                    
                    if result is True:
                        step.status = "completed"
                        step.executed_at = datetime.now()
                        completed.add(step.id)
                        made_progress = True
                    else:
                        step.status = "failed"
                        step.error = str(result) if result else "Unknown error"
                        failed.add(step.id)
                        made_progress = True
            
            if not made_progress:
                break
        
        plan.status = "completed" if len(completed) == len(plan.steps) else "partial"
        return plan
    
    def _execute_step(self, step: TaskStep) -> bool:
        """Execute a single step."""
        handler = self.registry.get_handler(step.action)
        
        if not handler:
            step.error = f"Unknown action: {step.action}"
            return False
        
        for attempt in range(self.max_retries):
            try:
                result = handler(**step.params)
                step.result = result
                return True
            except Exception as e:
                if attempt == self.max_retries - 1:
                    step.error = str(e)
                    return False
        
        return False

class ResponseSynthesizer:
    """Synthesizes a final response from step results."""
    
    SYSTEM_PROMPT = """You are a response synthesizer. Based on step results, provide a natural response to the user.

Keep responses:
- Concise and helpful
- In the agent's persona voice
- Focused on what was accomplished
- Clear about any failures"""

    def __init__(self, llm_client: OllamaClient, model: str):
        self.llm = llm_client
        self.model = model
    
    def synthesize(self, plan: ExecutionPlan) -> str:
        """Create a natural language response from step results."""
        steps_summary = []
        
        for step in plan.steps:
            status_icon = "✓" if step.status == "completed" else "✗"
            summary = f"{status_icon} {step.action}: "
            
            if step.status == "completed" and step.result:
                summary += str(step.result)[:100]
            elif step.status == "failed":
                summary += step.error or "failed"
            else:
                summary += step.status
            
            steps_summary.append(summary)
        
        results_text = "\n".join(steps_summary)
        
        prompt = f"""{self.SYSTEM_PROMPT}

Task: {plan.original_query}

Results:
{results_text}

Provide a natural response:"""

        request = GenerationRequest(
            model=self.model,
            prompt=prompt,
            temperature=0.7,
            max_tokens=256,
            stream=False
        )
        
        try:
            response = self.llm.generate(request)
            return response.response.strip()
        except:
            return f"Completed {len([s for s in plan.steps if s.status == 'completed'])} of {len(plan.steps)} steps."

class Orchestrator:
    """
    Main orchestrator for Dumclaw tier (<7B models).
    Coordinates decomposition, execution, and synthesis.
    """
    
    def __init__(
        self,
        llm_client: Optional[OllamaClient] = None,
        model: Optional[str] = None,
        config: Optional[OrchestratorConfig] = None
    ):
        self.llm = llm_client or OllamaClient()
        
        detector = ModelDetector()
        detection = detector.detect()
        
        if model:
            self.model = model
        elif detection.inference_model:
            self.model = detection.inference_model.name
        else:
            self.model = "llama3.2:3b"
        
        self.config = config or OrchestratorConfig()
        self.registry = StepRegistry()
        self._register_default_actions()
        
        self.decomposer = IntentDecomposer(self.llm, self.model)
        self.executor = StepExecutor(self.registry, self.config.max_retries)
        self.synthesizer = ResponseSynthesizer(self.llm, self.model)
    
    def _register_default_actions(self):
        """Register default built-in actions."""
        
        def respond(message: str = "") -> str:
            return message
        
        self.registry.register("respond", respond, {
            "name": "respond",
            "description": "Provide a text response to the user",
            "params": {"message": {"type": "string", "description": "The response text"}}
        })
        
        def search_memory(query: str) -> str:
            from dumclaw.memory import VectorStore
            store = VectorStore()
            results = store.search(query, top_k=3)
            if results:
                return f"Found {len(results)} similar: {results[0].user_message[:50]}..."
            return "No relevant memories found."
        
        self.registry.register("search_memory", search_memory, {
            "name": "search_memory",
            "description": "Search past interactions for relevant context",
            "params": {"query": {"type": "string", "description": "Search query"}}
        })
        
        def store_workaround(category: str, title: str, problem: str, solution: str) -> str:
            from dumclaw.memory import get_db
            db = get_db()
            db.add_workaround(category, title, problem, solution)
            return f"Stored workaround: {title}"
        
        self.registry.register("store_workaround", store_workaround, {
            "name": "store_workaround",
            "description": "Store a discovered workaround for future reference",
            "params": {
                "category": {"type": "string"},
                "title": {"type": "string"},
                "problem": {"type": "string"},
                "solution": {"type": "string"}
            }
        })
    
    def register_action(self, name: str, handler: Callable, schema: Dict):
        """Register a custom action."""
        self.registry.register(name, handler, schema)
    
    def process(self, query: str, context: Optional[Dict] = None) -> str:
        """
        Process a user query through the full orchestration pipeline.
        
        1. Decompose query into steps
        2. Validate and execute steps
        3. Synthesize response
        """
        plan = self.decomposer.decompose(query, self.registry.get_action_schemas())
        
        if len(plan.steps) > self.config.max_steps:
            plan.steps = plan.steps[:self.config.max_steps]
        
        if self.config.enable_reflection:
            plan = self._reflect_and_improve(plan)
        
        plan = self.executor.execute_plan(plan)
        
        response = self.synthesizer.synthesize(plan)
        
        return response
    
    def _reflect_and_improve(self, plan: ExecutionPlan) -> ExecutionPlan:
        """Reflect on plan and improve if needed."""
        if len(plan.steps) <= 1:
            return plan
        
        issues = []
        
        for i, step in enumerate(plan.steps):
            if step.dependencies:
                for dep_id in step.dependencies:
                    dep_idx = next((j for j, s in enumerate(plan.steps) if s.id == dep_id), -1)
                    if dep_idx >= i:
                        issues.append(f"Step {step.id} depends on later step {dep_id}")
        
        if issues and self.config.max_reflection_rounds > 0:
            self.config.max_reflection_rounds -= 1
            simplified_steps = []
            
            for step in plan.steps:
                if not issues or step.id not in [i.split()[2] for i in issues]:
                    simplified_steps.append(step)
            
            if simplified_steps:
                plan.steps = simplified_steps
        
        return plan
    
    def get_available_actions(self) -> List[str]:
        """List all registered actions."""
        return self.registry.list_actions()

def create_orchestrator(tier_override: Optional[str] = None) -> Orchestrator:
    """Factory to create orchestrator based on detected tier."""
    detector = ModelDetector()
    detection = detector.detect()
    
    if tier_override:
        tier = tier_override
    elif detection.inference_model:
        tier = detection.inference_model.tier
    else:
        tier = TIER_MINIMAL
    
    if tier == TIER_MINIMAL:
        return Orchestrator()
    
    return Orchestrator(config=OrchestratorConfig(max_steps=20))
