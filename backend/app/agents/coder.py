"""
Coder Agent — Devin-style autonomous coding specialist.
Generates, reviews, debugs, and refactors code.
"""

import logging

from app.llm.nim_client import nim_client

logger = logging.getLogger(__name__)

CODER_SYSTEM_PROMPT = """You are an expert software engineer (Devin-class).
You write production-quality, well-structured code.

Rules:
- Write clean, idiomatic code
- Include proper error handling
- Add comments for complex logic
- Follow language-specific best practices
- Consider edge cases
- Output complete, working code blocks"""


class CoderAgent:
    """Autonomous coding agent for software development tasks."""

    async def execute(self, task: str, context: str = "") -> str:
        """Execute a coding task."""
        full_prompt = task + context

        response = await nim_client.get_response(
            prompt=full_prompt,
            system_prompt=CODER_SYSTEM_PROMPT,
        )
        return response

    async def review_code(self, code: str, task: str = "") -> str:
        """Review code and suggest improvements."""
        response = await nim_client.get_response(
            prompt=f"""Review this code and suggest improvements:

Task context: {task}

Code:
```python
{code}
```

Analyze for:
1. Bugs and errors
2. Performance issues
3. Security concerns
4. Code style
5. Missing edge cases""",
            system_prompt="You are a senior code reviewer. Be thorough and constructive.",
        )
        return response

    async def debug(self, code: str, error: str) -> str:
        """Debug code and provide a fix."""
        response = await nim_client.get_response(
            prompt=f"""Debug this code:

Code:
{code}

Error:
{error}

Provide the fix and explanation.""",
            system_prompt="You are an expert debugger. Find root causes and fix them.",
        )
        return response


coder_agent = CoderAgent()
