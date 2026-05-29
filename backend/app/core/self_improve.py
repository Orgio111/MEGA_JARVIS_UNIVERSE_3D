"""
Self-Improvement Engine — the autonomous learning loop.
Evaluates results, decides retry/improve, refines prompts, and stores patterns.
"""

import logging
from typing import Optional

from app.llm.nim_client import nim_client
from app.core.evaluator import evaluator
from app.memory.qdrant_client import memory_client

logger = logging.getLogger(__name__)


class SelfImprovementEngine:
    """Autonomous self-improvement loop for agent execution."""

    def __init__(self, max_retries: int = 3, score_threshold: float = 80.0):
        self.max_retries = max_retries
        self.score_threshold = score_threshold

    async def improve(
        self,
        task: str,
        initial_prompt: str,
        executor_fn,
        context: Optional[dict] = None,
    ) -> dict:
        """Run the autonomous improvement loop.
        
        Args:
            task: The original task description
            initial_prompt: The prompt to execute
            executor_fn: Async function that takes a prompt and returns a result
            context: Optional execution context
            
        Returns:
            Dict with final result, score, and improvement history
        """
        state = {
            "task": task,
            "prompt": initial_prompt,
            "result": None,
            "score": 0.0,
            "attempt": 0,
            "history": [],
            "context": context or {},
        }

        while state["attempt"] < self.max_retries:
            state["attempt"] += 1

            # 1. Execute
            try:
                result = await executor_fn(state["prompt"], state["context"])
            except Exception as e:
                result = f"Execution error: {str(e)}"

            state["result"] = result

            # 2. Evaluate
            score = evaluator.evaluate(result, task)
            state["score"] = score

            state["history"].append({
                "attempt": state["attempt"],
                "score": score,
                "result_preview": result[:200] if result else "",
            })

            logger.info(f"Attempt {state['attempt']}: score={score:.1f}")

            # 3. Store in memory
            if score >= self.score_threshold:
                memory_client.store_success_pattern(task, result, score)
            else:
                memory_client.store_failure(task, result[:500])

            # 4. Success condition
            if score >= self.score_threshold:
                break

            # 5. Improve prompt for next attempt
            state["prompt"] = self._refine_prompt(task, result, score, state["attempt"])

        return state

    def _refine_prompt(self, task: str, result: str, score: float, attempt: int) -> str:
        """Refine the prompt based on previous attempt's result."""
        if score < 40:
            return f"""TASK: {task}

IMPORTANT: Previous attempt was insufficient. Be more:
- Detailed and thorough
- Structured with clear sections
- Specific and actionable
- Include code examples where relevant

Previous result was too brief or incorrect. Provide a complete response."""
        elif score < 60:
            return f"""TASK: {task}

Improve on this approach. Add:
- More detail and depth
- Step-by-step reasoning
- Concrete examples
- Edge case handling

Make the response more comprehensive and well-structured."""
        elif score < 80:
            return f"""TASK: {task}

Almost there. Polish the response by:
- Adding final details
- Improving structure
- Ensuring completeness
- Verifying accuracy

Make this production-quality."""

        return task

    def generate_improvement_goal(self, history: list) -> str:
        """Generate a new improvement goal based on execution history."""
        recent_scores = [h["score"] for h in history[-5:]]
        avg_score = sum(recent_scores) / max(len(recent_scores), 1)

        if avg_score < 50:
            return "Improve execution quality and completeness"
        elif avg_score < 70:
            return "Optimize response structure and depth"
        else:
            return "Add advanced features and edge case handling"


improvement_engine = SelfImprovementEngine()
