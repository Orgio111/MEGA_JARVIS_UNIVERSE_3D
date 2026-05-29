"""
WebSocket endpoint for real-time swarm visualization and control.
Streams agent updates, task events, and universe state to the frontend.
Uses the shared events module to avoid circular imports with swarm_engine.
"""

import json
import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.events import manager, broadcast_task_event

ws_router = APIRouter()


@ws_router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """Main WebSocket endpoint for real-time swarm communication."""
    await manager.connect(ws)
    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)

            # Handle incoming commands from the frontend
            if msg.get("type") == "ping":
                await ws.send_json({"type": "pong"})

            elif msg.get("type") == "run_task":
                # Forward to swarm engine (handled asynchronously)
                task = msg.get("payload", "")
                asyncio.create_task(_execute_and_stream(ws, task))

            elif msg.get("type") == "god_command":
                command = msg.get("payload", {}).get("command", "")
                asyncio.create_task(_execute_god_command(ws, command))

            elif msg.get("type") == "subscribe":
                # Subscribe to specific event types
                pass

    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)


async def _execute_and_stream(ws: WebSocket, task: str):
    """Execute a task and stream results back in real-time."""
    from app.core.swarm_engine import run_swarm

    await broadcast_task_event("start", task=task, status="planning")

    try:
        result = await run_swarm(task)

        await broadcast_task_event("complete", task=task, result=result, status="completed")
    except Exception as e:
        await broadcast_task_event("error", task=task, error=str(e), status="failed")


async def _execute_god_command(ws: WebSocket, command: str):
    """Execute a god-level system command."""
    from app.core.god_agent import god_agent_execute

    await ws.send_json({
        "type": "god_command_start",
        "data": {"command": command}
    })

    try:
        result = await god_agent_execute(command)

        await ws.send_json({
            "type": "god_command_result",
            "data": {"command": command, "result": result}
        })
    except Exception as e:
        await ws.send_json({
            "type": "god_command_error",
            "data": {"command": command, "error": str(e)}
        })
