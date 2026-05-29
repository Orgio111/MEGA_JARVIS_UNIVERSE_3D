"""
Evaluation Engine — scores agent outputs and judges quality.
Supports heuristic scoring and LLM-based evaluation.
"""

from app.llm.nim_client import nim_client


class Evaluator:
    """Scores agent execution results."""

    def evaluate(self, result: str, task: str = "") -> float:
        """Score a result from 0-100 based on quality heuristics."""
        score = 0.0

        if not result:
            return 0.0

        # Base score for having a result
        score += 30.0

        # Length indicates substance
        if len(str(result)) > 50:
            score += 15.0
        if len(str(result)) > 200:
            score += 10.0
        if len(str(result)) > 1000:
            score += 5.0

        # No errors is good
        result_lower = str(result).lower()
        if "error" not in result_lower:
            score += 15.0
        if "exception" not in result_lower:
            score += 5.0
        if "failed" not in result_lower:
            score += 5.0

        # Task relevance (if task provided)
        if task and any(word in result_lower for word in task.lower().split()):
            score += 10.0

        # Structure indicates quality
        if "```" in result:
            score += 5.0  # Code blocks
        if "\n1." in result or "\n- " in result:
            score += 5.0  # Structured lists
        if "**" in result or "# " in result:
            score += 5.0  # Markdown formatting

        return min(score, 100.0)

    async def llm_evaluate(self, task: str, result: str) -> dict:
        """Use LLM for deeper quality evaluation."""
        response = await nim_client.structured_response(
            prompt=f"""Evaluate this AI execution result.

Task:
{task}

Result:
{result[:2000]}

Provide:
- score (0-100)
- strengths (list)
- weaknesses (list)
- improvement suggestions""",
            system_prompt="You are a rigorous AI output evaluator. Return structured JSON.",
        )
        return response if isinstance(response, dict) else {"score": self.evaluate(result, task)}

    def score_result(self, result_data: dict) -> float:
        """Score a full result data structure."""
        result_str = str(result_data.get("result", ""))
        task_str = str(result_data.get("task", ""))
        return self.evaluate(result_str, task_str)


evaluator = Evaluator()
