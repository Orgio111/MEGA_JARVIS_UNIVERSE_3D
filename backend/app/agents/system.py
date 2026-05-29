"""
System Agent — OS command execution and system control specialist.
Manages file operations, command execution, and system automation.
"""

import logging
import subprocess
import shlex
from typing import Optional

from app.llm.nim_client import nim_client

logger = logging.getLogger(__name__)


class SystemAgent:
    """System control agent for OS operations."""

    async def execute(self, task: str, context: str = "") -> str:
        """Execute a system-related task."""
        response = await nim_client.get_response(
            prompt=task + context,
            system_prompt="""You are a system administration expert.
Provide clear command-line instructions, scripts, and explanations.
Always include safety warnings for destructive operations.""",
        )
        return response

    async def run_command(self, command: str, cwd: Optional[str] = None) -> dict:
        """Run a system command safely."""
        try:
            # Parse command safely
            args = shlex.split(command)
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=cwd,
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Command timed out"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def analyze_logs(self, logs: str) -> str:
        """Analyze system logs for issues."""
        response = await nim_client.get_response(
            prompt=f"""Analyze these system logs:

{logs[:3000]}

Identify:
- Errors and warnings
- Performance issues
- Security concerns
- Recommended actions""",
            system_prompt="You are a senior DevOps/SRE engineer analyzing system logs.",
        )
        return response


system_agent = SystemAgent()
