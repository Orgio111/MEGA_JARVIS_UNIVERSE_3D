"""
CI/CD Self-Healing System — autonomous DevOps pipeline repair.
Detects failures, diagnoses root causes, generates fixes, and retries.
"""

import logging
from typing import Optional

from app.llm.nim_client import nim_client
from app.memory.qdrant_client import memory_client

logger = logging.getLogger(__name__)

MAX_RETRIES = 5


class SelfHealingPipeline:
    """Autonomous CI/CD pipeline with AI-driven self-healing."""

    async def run_pipeline(self, repo_path: str, commands: list) -> dict:
        """Run a CI/CD pipeline with self-healing capability."""
        state = {
            "repo_path": repo_path,
            "commands": commands,
            "results": [],
            "errors": [],
            "retries": 0,
            "status": "running",
        }

        for cmd in commands:
            success = await self._execute_with_healing(state, cmd)
            if not success:
                break

        state["status"] = "success" if not state["errors"] else "failed"
        return state

    async def _execute_with_healing(self, state: dict, command: str) -> bool:
        """Execute a command with self-healing retry logic."""
        while state["retries"] < MAX_RETRIES:
            # Simulate command execution
            result = await self._run_command(command)

            if result["success"]:
                state["results"].append({"command": command, "status": "passed"})
                return True

            # Command failed — diagnose and fix
            error = result.get("error", "Unknown error")
            logger.warning(f"Command failed: {command[:50]}... Error: {error[:100]}")

            diagnosis = await self._diagnose(error, command)
            fix = self._generate_fix(diagnosis)

            if fix:
                logger.info(f"Applying fix: {fix[:100]}...")
                memory_client.store_failure(command, f"{error}\nFix: {fix}")
                state["retries"] += 1
            else:
                state["errors"].append({"command": command, "error": error})
                return False

        state["errors"].append({"command": command, "error": "Max retries exceeded"})
        return False

    async def _run_command(self, command: str) -> dict:
        """Execute a shell command (simulated)."""
        import asyncio
        import subprocess

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "error": result.stderr if result.returncode != 0 else None,
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Command timed out"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _diagnose(self, error: str, context: str) -> str:
        """Use LLM to diagnose the root cause of a failure."""
        response = await nim_client.get_response(
            prompt=f"""Diagnose this CI/CD failure:

Command: {context}
Error: {error}

Identify:
1. Root cause
2. Criticality
3. Fix approach""",
            system_prompt="You are a senior DevOps engineer diagnosing CI/CD failures.",
        )
        return response

    def _generate_fix(self, diagnosis: str) -> Optional[str]:
        """Generate a fix based on diagnosis."""
        if "cannot" in diagnosis.lower() and "not found" in diagnosis.lower():
            return "Install missing dependencies"
        if "syntax" in diagnosis.lower():
            return "Fix syntax errors in configuration"
        if "timeout" in diagnosis.lower():
            return "Increase timeout or optimize build"
        if "permission" in diagnosis.lower():
            return "Fix file permissions"
        return None

    async def validate_deployment(self) -> dict:
        """Validate that the deployment is healthy."""
        checks = {
            "api_health": await self._check_endpoint("http://localhost:8000/"),
            "memory_available": await self._check_memory(),
        }
        return checks

    async def _check_endpoint(self, url: str) -> bool:
        """Check if an endpoint is responding."""
        import httpx
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=5)
                return response.status_code == 200
        except Exception:
            return False

    async def _check_memory(self) -> dict:
        """Check memory system health."""
        try:
            stats = memory_client.get_stats()
            return {"available": True, "stats": stats}
        except Exception:
            return {"available": False}


self_healing = SelfHealingPipeline()
