"""
WebSocket endpoint for real-time swarm visualization and control.
Full God Version: handles all 8 module event types.
Uses the shared events module to avoid circular imports.

Backpressure:
- Each connection gets a send queue + background sender (see events.py)
- Slow consumers drop oldest messages instead of blocking the broadcast
- In-flight tasks are cancelled when the WebSocket disconnects
"""

import json
import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.events import manager, broadcast_task_event, MessageFrame

ws_router = APIRouter()


@ws_router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """Main WebSocket endpoint for real-time swarm communication."""
    conn_id = await manager.connect(ws)
    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)
            msg_type = msg.get("type", "")
            payload = msg.get("payload", {})

            if msg_type == "ping":
                await ws.send_json({"type": "pong"})

            # ─── Swarm Tasks ────────────────────────────────────
            elif msg_type == "run_task":
                if isinstance(payload, str):
                    task = payload
                else:
                    task = payload.get("task", "")
                t = asyncio.create_task(_execute_and_stream(ws, task))
                manager.track_task(conn_id, t)

            # ─── God Commands ────────────────────────────────────
            elif msg_type == "god_command":
                command = payload.get("command", "")
                t = asyncio.create_task(_execute_god_command(ws, command))
                manager.track_task(conn_id, t)

            # ─── Universe Control ────────────────────────────────
            elif msg_type == "universe_mutate":
                from app.universe.full_universe import full_universe
                prop = payload.get("property", "gravity")
                value = payload.get("value", 0.0)
                for zone in full_universe.zone_manager.zones.values():
                    if hasattr(zone, prop):
                        current = getattr(zone, prop)
                        setattr(zone, prop, max(0.0, min(1.0, current + value)))
                frame = MessageFrame("universe_mutated", payload=payload)
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            elif msg_type == "set_simulation_speed":
                from app.universe.full_universe import full_universe
                speed = max(0.0, min(10.0, payload.get("speed", 1.0)))
                full_universe.tick_engine.set_speed(speed)
                frame = MessageFrame("speed_set", payload={"speed": speed})
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            elif msg_type == "reset_universe":
                from app.universe.full_universe import full_universe
                from app.universe.physics_engine import UniversePhysics
                from app.universe.civilization_engine import CivilizationEngine
                full_universe.reset()
                UniversePhysics().reset()
                CivilizationEngine().reset()
                frame = MessageFrame("universe_reset")
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            # ─── God Meta-Loop ──────────────────────────────────
            elif msg_type == "set_permission_level":
                from app.core.god_meta_loop import god_meta_loop, PermissionLevel
                level = payload.get("level", "restricted")
                try:
                    god_meta_loop.permissions.set_level(PermissionLevel(level))
                    frame = MessageFrame("permission_set", payload={"level": level})
                    await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})
                except ValueError:
                    frame = MessageFrame("error", payload={"message": f"Invalid level: {level}"})
                    await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            elif msg_type == "set_sandbox_mode":
                from app.core.god_meta_loop import god_meta_loop
                enabled = payload.get("enabled", True)
                god_meta_loop.sandbox.set_sandbox_mode(enabled)
                frame = MessageFrame("sandbox_set", payload={"enabled": enabled})
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            # ─── DevOps ─────────────────────────────────────────
            elif msg_type == "chaos_control":
                from app.core.devops_runtime import ChaosAction
                action = payload.get("action", "start")
                if action == "enable":
                    from app.core.devops_runtime import runtime_monitor
                    runtime_monitor.chaos_testing.enable()
                    frame = MessageFrame("chaos_enabled")
                    await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})
                elif action == "disable":
                    from app.core.devops_runtime import runtime_monitor
                    runtime_monitor.chaos_testing.disable()
                    frame = MessageFrame("chaos_disabled")
                    await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            # ─── Memory ─────────────────────────────────────────
            elif msg_type == "trigger_compression":
                from app.memory.living_memory import living_memory
                t = asyncio.create_task(living_memory.run_compression())
                manager.track_task(conn_id, t)
                frame = MessageFrame("compression_started")
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

            # ─── Replication ────────────────────────────────────
            elif msg_type == "replicate":
                from app.replication.advanced_clone import advanced_clone_engine
                name = payload.get("name", "jarvis-replica")
                t = asyncio.create_task(advanced_clone_engine.replicate(name))
                manager.track_task(conn_id, t)
                # Wait for and send result
                result = await t
                frame = MessageFrame("replication_result", payload=result)
                await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

    except WebSocketDisconnect:
        manager.disconnect(conn_id)
    except Exception:
        manager.disconnect(conn_id)


async def _execute_and_stream(ws: WebSocket, task: str):
    """Execute a task and stream results back in real-time."""
    from app.core.swarm_engine import run_swarm

    await broadcast_task_event("start", task=task, status="planning")

    try:
        result = await run_swarm(task)
        await broadcast_task_event("complete", task=task, result=result, status="completed")
    except asyncio.CancelledError:
        await broadcast_task_event("cancelled", task=task, status="cancelled")
    except Exception as e:
        await broadcast_task_event("error", task=task, error=str(e), status="failed")


async def _execute_god_command(ws: WebSocket, command: str):
    """Execute a god-level system command."""
    from app.core.god_agent import god_agent

    frame = MessageFrame("god_command_start", payload={"command": command})
    await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})

    try:
        result = await god_agent.process_command(command, {})
        frame = MessageFrame("god_command_result", payload={"command": command, "result": result})
        await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})
    except asyncio.CancelledError:
        pass
    except Exception as e:
        frame = MessageFrame("god_command_error", payload={"command": command, "error": str(e)})
        await ws.send_json({"frame_type": frame.frame_type, "ts": frame.ts, "payload": frame.payload})
