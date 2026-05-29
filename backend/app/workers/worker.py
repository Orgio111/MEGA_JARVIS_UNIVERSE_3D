"""
Async worker for executing swarm tasks in the background.
Consumes tasks from Redis queue and executes them.
"""

import asyncio
import logging
import signal
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Stream consumer configuration (can be overridden by env via app.config settings later)
STREAM_KEY = "event_stream"          # Must match producer stream name
CONSUMER_GROUP = "jarvis-workers"   # Consumer group name
CONSUMER_NAME_PREFIX = "worker"     # Consumer name prefix
READ_BLOCK_MS = 2000
READ_COUNT = 10


async def process_task(task: dict):
    """Process a task from the queue."""
    task_type = task.get("type", "llm")
    payload = task.get("payload", "")
    task_id = task.get("id", "unknown")

    logger.info(f"Worker processing task {task_id}: {task_type}")

    # Import here to avoid circular imports
    from app.core.swarm_engine import run_swarm

    try:
        # run_swarm signature: (task: str, mode: str="auto")
        result = await run_swarm(payload)
        logger.info(
            f"Task {task_id} completed with score: {result.get('score', 0)}"
        )
        return result
    except Exception as e:
        logger.error(f"Task {task_id} failed: {e}")
        return {"error": str(e)}


def _get_consumer_name() -> str:
    import uuid

    return f"{CONSUMER_NAME_PREFIX}-{uuid.uuid4().hex[:8]}"


async def _ensure_consumer_group(redis, stream_key: str, group: str):
    """Create the consumer group if it doesn't exist."""
    try:
        # '$' means start from new messages only
        await redis.xgroup_create(stream_key, group, id="$", mkstream=True)
        logger.info(f"Created Redis consumer group '{group}' on '{stream_key}'")
    except Exception as e:
        # BUSYGROUP is expected if group already exists
        msg = str(e).lower()
        if "busygroup" in msg or "group name already exists" in msg:
            logger.info(f"Consumer group '{group}' already exists")
        else:
            logger.warning(f"Could not create consumer group: {e}")


async def worker_loop(redis_url: Optional[str] = None):
    """Redis Streams consumer worker (XREADGROUP + XACK)."""
    from app.config import settings

    import redis.asyncio as aioredis

    # Prefer app.config settings
    host = getattr(settings, "REDIS_HOST", "localhost")
    port = getattr(settings, "REDIS_PORT", 6379)
    db = getattr(settings, "REDIS_DB", 0)

    # If redis_url is passed, use it; otherwise build from host/port.
    if redis_url:
        redis = aioredis.from_url(redis_url, decode_responses=True)
    else:
        redis = aioredis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True,
        )

    consumer_name = _get_consumer_name()

    await redis.ping()
    await _ensure_consumer_group(redis, STREAM_KEY, CONSUMER_GROUP)

    logger.info(
        f"Swarm worker started. stream='{STREAM_KEY}', group='{CONSUMER_GROUP}', consumer='{consumer_name}'"
    )

    running = True

    def _stop():
        nonlocal running
        running = False

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _stop)
        except NotImplementedError:
            # Windows: signal handlers may not be supported the same way
            pass

    try:
        while running:
            try:
                # Consumer group read:
                # stream_keys -> [STREAM_KEY]
                # group -> CONSUMER_GROUP
                # consumer -> consumer_name
                # noack=False => we will XACK after processing
                resp = await redis.xreadgroup(
                    groupname=CONSUMER_GROUP,
                    consumername=consumer_name,
                    streams={STREAM_KEY: ">"},
                    count=READ_COUNT,
                    block=READ_BLOCK_MS,
                )

                if not resp:
                    continue

                # resp format: [(stream_name, [ {id: msgdict}, ... ])]
                for stream_name, messages in resp:
                    for message_id, message_fields in messages:
                        # message_fields comes as dict of field->value (decode_responses=True)
                        # In our event bus, we publish event_id/event_type.
                        # For worker task execution, we support a few payload formats.
                        task = {}

                        # Common fields from app/core/event_kernel.py
                        if "event_type" in message_fields:
                            task["type"] = message_fields.get("event_type", "llm")

                        # If payload json is included, prefer it
                        if "payload" in message_fields:
                            payload_raw = message_fields.get("payload")
                            if payload_raw:
                                # payload could be JSON string or plain string
                                if isinstance(payload_raw, str) and payload_raw.strip().startswith("{"):
                                    import json

                                    try:
                                        task.update(json.loads(payload_raw))
                                    except Exception:
                                        task["payload"] = payload_raw
                                else:
                                    task["payload"] = payload_raw

                        # If full task json is included
                        if "task_json" in message_fields:
                            import json

                            try:
                                task.update(json.loads(message_fields["task_json"]))
                            except Exception:
                                pass

                        # If event payload is in "data"
                        if "data" in message_fields and "payload" not in task:
                            task["payload"] = message_fields.get("data", "")

                        task_id = message_fields.get("event_id") or message_fields.get("id") or message_id
                        task["id"] = task.get("id", task_id)

                        # Process
                        result = await process_task(task)

                        # TODO: optionally write result to another stream/kv.
                        # For now: just log.
                        logger.info(
                            f"ACK message stream='{stream_name}' id='{message_id}' result_score={getattr(result, 'get', lambda *_: 0)('score', 0) if isinstance(result, dict) else 0}"
                        )

                        # Acknowledge
                        await redis.xack(STREAM_KEY, CONSUMER_GROUP, message_id)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker error: {e}")
                await asyncio.sleep(2)

    finally:
        try:
            await redis.close()
        except Exception:
            pass
        logger.info("Swarm worker stopped")


if __name__ == "__main__":
    asyncio.run(worker_loop())
