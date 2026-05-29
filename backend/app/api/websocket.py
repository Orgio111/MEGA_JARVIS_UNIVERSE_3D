"""
WebSocket endpoint for real-time swarm visualization and control.
Full God Version: handles all 8 module event types.
Uses the shared events module to avoid circular imports.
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
            msg_type = msg.get("type", "")
            payload = msg.get("payload", {})

            if msg_type == "ping":
                await ws.send_json({"type": "pong"})

            # ─── Swarm Tasks ────────────────────────────────────
            elif msg_type == "run_task":
                task = payload.get("task", "")
                asyncio.create_task(_execute_and_stream(ws, task))

            # ─── God Commands ────────────────────────────────────
            elif msg_type == "god_command":
                command = payload.get("command", "")
                asyncio.create_task(_execute_god_command(ws, command))

            # ─── Universe Control ────────────────────────────────
            elif msg_type == "universe_mutate":
                from app.universe.full_universe import full_universe
                prop = payload.get("property", "gravity")
                value = payload.get("value", 0.0)
                for zone in full_universe.zone_manager.zones.values():
                    if hasattr(zone, prop):
                        current = getattr(zone, prop)
                        setattr(zone, prop, max(0.0, min(1.0, current + value)))
                await ws.send_json({"type": "universe_mutated", "data": payload})

            elif msg_type == "set_simulation_speed":
                from app.universe.full_universe import full_universe
                speed = max(0.0, min(10.0, payload.get("speed", 1.0)))
                full_universe.tick_engine.set_speed(speed)
                await ws.send_json({"type": "speed_set", "data": {"speed": speed}})

            elif msg_type == "reset_universe":
                from app.universe.full_universe import full_universe
                from app.universe.physics_engine import UniversePhysics
                from app.universe.civilization_engine import CivilizationEngine
                full_universe.reset()
                UniversePhysics().reset()
                CivilizationEngine().reset()
                await ws.send_json({"type": "universe_reset"})

            # ─── God Meta-Loop ──────────────────────────────────
            elif msg_type == "set_permission_level":
                from app.core.god_meta_loop import god_meta_loop, PermissionLevel
                level = payload.get("level", "restricted")
                try:
                    god_meta_loop.permissions.set_level(PermissionLevel(level))
                    await ws.send_json({"type": "permission_set", "data": {"level": level}})
                except ValueError:
                    await ws.send_json({"type": "error", "data": {"message": f"Invalid level: {level}"}})

            elif msg_type == "set_sandbox_mode":
                from app.core.god_meta_loop import god_meta_loop
                enabled = payload.get("enabled", True)
                god_meta_loop.sandbox.set_sandbox_mode(enabled)
                await ws.send_json({"type": "sandbox_set", "data": {"enabled": enabled}})

            # ─── DevOps ─────────────────────────────────────────
            elif msg_type == "chaos_control":
                from app.core.devops_runtime import ChaosAction
                action = payload.get("action", "start")
                if action == "enable":
                    from app.core.devops_runtime import runtime_monitor
                    runtime_monitor.chaos_testing.enable()
                    await ws.send_json({"type": "chaos_enabled"})
                elif action == "disable":
                    from app.core.devops_runtime import runtime_monitor
                    runtime_monitor.chaos_testing.disable()
                    await ws.send_json({"type": "chaos_disabled"})

            # ─── Memory ─────────────────────────────────────────
            elif msg_type == "trigger_compression":
                from app.memory.living_memory import living_memory
                asyncio.create_task(living_memory.run_compression())
                await ws.send_json({"type": "compression_started"})

            # ─── Replication ────────────────────────────────────
            elif msg_type == "replicate":
                from app.replication.advanced_clone import advanced_clone_engine
                name = payload.get("name", "jarvis-replica")
                result = await advanced_clone_engine.replicate(name)
                await ws.send_json({"type": "replication_result", "data": result})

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
