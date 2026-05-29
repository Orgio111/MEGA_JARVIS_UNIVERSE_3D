"""
Async worker for executing swarm tasks in the background.
Consumes tasks from Redis queue and executes them.
"""

import asyncio
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def process_task(task: dict):
    """Process a task from the queue."""
    task_type = task.get("type", "llm")
    payload = task.get("payload", "")
    task_id = task.get("id", "unknown")

    logger.info(f"Worker processing task {task_id}: {task_type}")

    # Import here to avoid circular imports
    from app.core.swarm_engine import run_swarm

    try:
        result = await run_swarm(payload)
        logger.info(f"Task {task_id} completed with score: {result.get('score', 0)}")
        return result
    except Exception as e:
        logger.error(f"Task {task_id} failed: {e}")
        return {"error": str(e)}


async def worker_loop():
    """Main worker loop — polls for tasks continuously."""
    logger.info("Swarm worker started. Waiting for tasks...")

    while True:
        try:
            # Simulate checking for tasks
            # In production, this would poll Redis for new tasks
            await asyncio.sleep(1)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Worker error: {e}")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(worker_loop())
