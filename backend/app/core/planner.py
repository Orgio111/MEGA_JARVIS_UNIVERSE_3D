"""
Planner Agent — breaks down user tasks into executable steps.
Routes tasks to appropriate specialist agents.
"""

import re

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

    async def plan(self, task: str) -> list:
        """Decompose a task into a list of execution steps.
        
        Uses rule-based planning first for speed.
        Falls back to LLM only for tasks with multiple intent keywords.
        """
        # Start with fast rule-based planning
        steps = self._rule_based_plan(task)
        
        # Only use LLM planning for multi-intent tasks (2+ keyword categories)
        complex_keywords = {"search", "find", "code", "write", "implement", "build",
                          "analyze", "research", "deploy", "compare", "test", "debug"}
        task_words = set(re.sub(r'[^\w\s]', '', task.lower()).split())
        matched = len(complex_keywords & task_words)
        
        if matched >= 2:
            try:
                response = await nim_client.structured_response(
                    prompt=f"Break this task into execution steps:\n\n{task}",
                    system_prompt=self.PLANNER_SYSTEM_PROMPT,
                )
                if isinstance(response, dict) and "steps" in response:
                    llm_steps = response["steps"]
                    if (isinstance(llm_steps, list)
                            and all(isinstance(s, dict) and "type" in s and "payload" in s for s in llm_steps)):
                        return llm_steps
            except Exception:
                pass
        
        return steps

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
