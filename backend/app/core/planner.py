"""
Planner Agent — breaks down user tasks into executable steps.
Routes tasks to appropriate specialist agents.
"""

from app.llm.nim_client import nim_client


class PlannerAgent:
    """Breaks tasks into steps and routes to appropriate agents."""

    PLANNER_SYSTEM_PROMPT = """You are a senior AI system architect and planner.
Your job is to decompose user tasks into clear, executable steps.

For each task, determine:
1. What type of work is needed (code, research, browser, system, analysis)
2. The sequence of steps
3. Dependencies between steps
4. Expected outputs

Return your analysis in structured form."""

    def plan(self, task: str) -> list:
        """Decompose a task into a list of execution steps."""
        # First, try LLM-based planning
        try:
            response = nim_client.structured_response(
                prompt=f"Break this task into execution steps:\n\n{task}",
                system_prompt=self.PLANNER_SYSTEM_PROMPT,
            )
            if isinstance(response, dict) and "steps" in response:
                return response["steps"]
        except Exception:
            pass

        # Fallback: rule-based planning
        return self._rule_based_plan(task)

    def _rule_based_plan(self, task: str) -> list:
        """Simple rule-based task decomposition."""
        task_lower = task.lower()
        steps = []

        if any(w in task_lower for w in ["search", "find", "look up", "browse", "google"]):
            steps.append({"type": "browser", "payload": task, "description": "Search the web"})

        if any(w in task_lower for w in ["code", "write", "implement", "build", "create", "function"]):
            steps.append({"type": "code", "payload": task, "description": "Write code"})

        if any(w in task_lower for w in ["run", "execute", "command", "terminal", "shell"]):
            steps.append({"type": "system", "payload": task, "description": "Execute system command"})

        if any(w in task_lower for w in ["analyze", "research", "summarize", "compare"]):
            steps.append({"type": "research", "payload": task, "description": "Research and analyze"})

        if any(w in task_lower for w in ["deploy", "ci", "cd", "pipeline", "build"]):
            steps.append({"type": "devops", "payload": task, "description": "DevOps pipeline"})

        # Default: general LLM processing
        if not steps:
            steps.append({"type": "llm", "payload": task, "description": "General AI processing"})

        return steps


planner = PlannerAgent()
