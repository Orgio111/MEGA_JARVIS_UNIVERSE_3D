"""
Native Worker Registry — discovers, registers, and dispatches to
high-performance workers (Python fallback or Rust/Go native).

Usage:
    registry = NativeWorkerRegistry()
    registry.register("physics", PhysicsFallbackWorker())

    # Later, when a native .so/.dll is deployed:
    # registry.register("physics", RustPhysicsWorker("/path/to/libphysics.so"))

    output = await registry.dispatch("physics", "compute_physics", input_data)
"""

import asyncio
import importlib
import logging
import time
from typing import Any, Optional

from app.native.contracts import (
    PhysicsWorker,
    CivilizationWorker,
    SimulationWorker,
    WorkerType,
    NativeModuleInfo,
    PhysicsInput,
    PhysicsOutput,
    CivilizationInput,
    CivilizationOutput,
    TickInput,
    TickOutput,
)

logger = logging.getLogger(__name__)


class NativeWorkerRegistry:
    """Central registry for all high-performance workers.

    Maintains a mapping of WorkerType → worker instance and supports
    dynamic discovery of native modules from configured paths.
    """

    def __init__(self):
        self._workers: dict[WorkerType, Any] = {}
        self._module_info: dict[WorkerType, NativeModuleInfo] = {}
        self._discovery_lock = asyncio.Lock()

    # ─── Registration ─────────────────────────────────────────

    def register(self, worker_type: WorkerType, worker: Any,
                 info: Optional[NativeModuleInfo] = None) -> None:
        """Register a worker implementation for the given type.

        Args:
            worker_type: Which contract this worker satisfies.
            worker: An instance fulfilling the corresponding ABC.
            info: Optional metadata about the native module.
        """
        self._workers[worker_type] = worker
        if info:
            self._module_info[worker_type] = info
        else:
            self._module_info[worker_type] = NativeModuleInfo(
                name=worker_type.value,
                language="python",
                healthy=True,
                last_heartbeat=time.time(),
            )
        logger.info(
            "Registered worker '%s' (lang=%s)",
            worker_type.value,
            self._module_info[worker_type].language,
        )

    def unregister(self, worker_type: WorkerType) -> None:
        """Remove a worker registration (e.g. when native module unloads)."""
        self._workers.pop(worker_type, None)
        self._module_info.pop(worker_type, None)
        logger.info("Unregistered worker '%s'", worker_type.value)

    # ─── Dispatch ─────────────────────────────────────────────

    async def dispatch_physics(self, input_data: PhysicsInput) -> PhysicsOutput:
        """Dispatch a physics computation to the registered PhysicsWorker."""
        worker = self._get(WorkerType.PHYSICS, PhysicsWorker)
        return await worker.compute_physics(input_data)

    async def dispatch_civilization(self, input_data: CivilizationInput) -> CivilizationOutput:
        """Dispatch a civilization update to the registered CivilizationWorker."""
        worker = self._get(WorkerType.CIVILIZATION, CivilizationWorker)
        return await worker.update(input_data)

    async def dispatch_tick(self, input_data: TickInput) -> TickOutput:
        """Dispatch a simulation tick to the registered SimulationWorker."""
        worker = self._get(WorkerType.SIMULATION, SimulationWorker)
        return await worker.execute_tick(input_data)

    # ─── Discovery ────────────────────────────────────────────

    async def discover_native_modules(self, paths: list[str]) -> None:
        """Scan configured paths for native (.so/.dll/.dylib) modules.

        This is a future-proofing hook — once Rust/Go modules ship,
        they can be discovered here and registered automatically.

        Args:
            paths: Absolute or relative paths to scan for native libs.
        """
        async with self._discovery_lock:
            for path in paths:
                logger.debug("Scanning for native modules: %s", path)
                # --- Placeholder for future native discovery ---
                # Example:
                #   import ctypes
                #   lib = ctypes.CDLL(os.path.join(path, "libphysics.so"))
                #   if lib.init():
                #       self.register(WorkerType.PHYSICS, RustPhysicsWrapper(lib))
                pass

    # ─── Health ───────────────────────────────────────────────

    def is_healthy(self, worker_type: WorkerType) -> bool:
        """Check if a worker type is registered and healthy."""
        info = self._module_info.get(worker_type)
        if info is None:
            return False
        return info.healthy

    def get_module_info(self, worker_type: WorkerType) -> Optional[NativeModuleInfo]:
        """Get metadata about the registered module for a worker type."""
        return self._module_info.get(worker_type)

    def get_all_status(self) -> dict[str, dict]:
        """Return status of all registered workers (for /health endpoint)."""
        status = {}
        for wt in WorkerType:
            info = self._module_info.get(wt)
            if info:
                status[wt.value] = {
                    "registered": True,
                    "language": info.language,
                    "healthy": info.healthy,
                    "version": info.version,
                }
            else:
                status[wt.value] = {
                    "registered": False,
                    "language": "",
                    "healthy": False,
                }
        return status

    # ─── Internal ─────────────────────────────────────────────

    def _get(self, worker_type: WorkerType, expected_cls: type) -> Any:
        """Get a registered worker, raising a clear error if missing."""
        worker = self._workers.get(worker_type)
        if worker is None:
            raise RuntimeError(
                f"No worker registered for '{worker_type.value}'. "
                f"Call register() with a {expected_cls.__name__} instance first."
            )
        if not isinstance(worker, expected_cls):
            raise TypeError(
                f"Worker for '{worker_type.value}' is not a {expected_cls.__name__} "
                f"(got {type(worker).__name__})"
            )
        return worker


# ─── Singleton ───────────────────────────────────────────────

native_worker_registry = NativeWorkerRegistry()
