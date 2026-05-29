"""
Go Physics Bridge — ctypes wrapper around the Go shared library.

Loads `physics.dll` (Windows) / `libphysics.so` (Linux/macOS) at runtime
and provides an implementation of the PhysicsWorker ABC that delegates
all computation to the Go native module via JSON-based C exports.

Memory management:
  Go's C.CString allocates on the C heap using the system malloc.
  The returned *C.char pointers are freed via libc's free() after
  the JSON string has been read into a Python object.
"""

import ctypes
import json
import logging
import os
import platform
import time
from ctypes import (
    CDLL,
    POINTER,
    RTLD_GLOBAL,
    c_char_p,
    c_double,
    c_float,
    c_int,
    c_void_p,
)
from typing import Optional

from app.native.contracts import (
    PhysicsWorker,
    PhysicsInput,
    PhysicsOutput,
    TerrainParams,
    CosmicPhenomenon,
)

logger = logging.getLogger(__name__)

# ─── Platform helpers ────────────────────────────────────────


def _find_lib() -> Optional[str]:
    """Locate the Go shared library, searching several known paths."""
    system = platform.system()
    lib_name = (
        "physics.dll" if system == "Windows" else
        "libphysics.so" if system == "Linux" else
        "libphysics.dylib"
    )

    # Priority-ordered search paths
    search_paths = [
        os.path.join(os.path.dirname(__file__), "..", "..", "native", "go-physics-worker"),
        os.path.join(os.path.dirname(__file__), "..", "..", "native"),
        os.path.join(os.getcwd(), "native", "go-physics-worker"),
        os.path.join(os.getcwd(), "native"),
    ]

    for base in search_paths:
        candidate = os.path.normpath(os.path.join(base, lib_name))
        if os.path.isfile(candidate):
            return candidate

    return None


def _load_cdll(lib_path: str) -> CDLL:
    """Load the Go shared library with platform-specific flags."""
    if platform.system() == "Linux":
        # RTLD_GLOBAL so Go runtime symbols are visible to any subsequent
        # library loads (needed for Go's runtime init in -buildmode=c-shared)
        return CDLL(lib_path, mode=RTLD_GLOBAL)
    return CDLL(lib_path)


def _get_free_func(lib: CDLL):
    """Return the libc free function appropriate for the platform.

    Go's C.CString uses the system malloc, so we free via the same CRT.
    """
    if platform.system() == "Windows":
        # Go on Windows links against msvcrt
        from ctypes import windll
        return windll.msvcrt.free
    else:
        # Linux / macOS — use libc's free
        from ctypes import CDLL as _CDLL
        try:
            return _CDLL("libc.so.6").free
        except OSError:
            return _CDLL("libc.dylib").free


# ─── C function signature setup ──────────────────────────────


def _setup_fn(lib: CDLL, name: str, argtypes: list, restype):
    """Configure a function on the loaded library with types."""
    fn = getattr(lib, name)
    fn.argtypes = argtypes
    fn.restype = restype
    return fn


# ─── GoPhysicsWorker ─────────────────────────────────────────


class GoPhysicsWorker(PhysicsWorker):
    """PhysicsWorker backed by a Go shared library.

    All compute-intensive physics operations are delegated to the Go
    native module via JSON-encoded C function calls.  Falls back to
    a clear error message if the DLL cannot be loaded.
    """

    def __init__(self, lib_path: Optional[str] = None):
        self._lib: Optional[CDLL] = None
        self._free_func = None
        self._available = False
        self._load_error: Optional[str] = None

        path = lib_path or _find_lib()
        if not path:
            self._load_error = (
                f"Go physics library not found. "
                f"Searched standard paths. "
                f"Expected: physics.dll / libphysics.so / libphysics.dylib"
            )
            logger.warning("GoPhysicsWorker: %s", self._load_error)
            return

        try:
            lib = _load_cdll(path)
            self._free_func = _get_free_func(lib)
            self._SetupFunctions(lib)
            self._lib = lib
            self._available = True
            logger.info("GoPhysicsWorker loaded from %s", path)
        except Exception as exc:
            self._load_error = f"Failed to load Go library: {exc}"
            logger.error("GoPhysicsWorker: %s", self._load_error)

    # ─── ctypes setup ────────────────────────────────────────

    def _SetupFunctions(self, lib: CDLL) -> None:
        """Configure arg/return types for all Go exports."""
        # Use c_void_p as restype so we get the raw C pointer back,
        # then read the string via ctypes.string_at() and free it.
        _setup_fn(lib, "ComputePhysics", [c_char_p], c_void_p)
        _setup_fn(lib, "GetTerrain", [c_char_p], c_void_p)
        _setup_fn(lib, "GetPhenomena", [c_char_p], c_void_p)
        _setup_fn(lib, "ResetPhysics", [], None)
        _setup_fn(lib, "GetStateJSON", [], c_void_p)

    # ─── Memory helpers ──────────────────────────────────────

    def _call_go(self, fn_name: str, input_json: Optional[str] = None) -> str:
        """Call a Go export that returns a C string, free it, return Python str.

        restype is c_void_p so we get the raw C pointer, then:
        1. ctypes.string_at() reads the null-terminated string into Python bytes
        2. free() releases the C heap memory
        3. decode() returns the Python str
        """
        fn = getattr(self._lib, fn_name)
        arg = c_char_p(input_json.encode("utf-8")) if input_json else None
        raw_ptr = fn(arg)
        if not raw_ptr:
            return ""
        try:
            return ctypes.string_at(raw_ptr).decode("utf-8")
        finally:
            self._free_func(raw_ptr)

    # ─── PhysicsWorker contract ──────────────────────────────

    @property
    def available(self) -> bool:
        """Whether the Go library was successfully loaded."""
        return self._available

    @property
    def load_error(self) -> Optional[str]:
        """Error message if loading failed."""
        return self._load_error

    async def compute_physics(self, input_data: PhysicsInput) -> PhysicsOutput:
        """Delegate to Go ComputePhysics via JSON."""
        if not self._available:
            raise RuntimeError(
                f"GoPhysicsWorker not available: {self._load_error}"
            )

        payload = {
            "memories": [
                {
                    "task": m.task,
                    "result": m.result,
                    "score": m.score,
                    "metadata": m.metadata,
                }
                for m in input_data.memories
            ],
            "tick": input_data.tick,
            "zone": (
                {
                    "id": input_data.zone.id,
                    "name": input_data.zone.name,
                    "zone_type": input_data.zone.zone_type,
                    "position": input_data.zone.position,
                    "size": input_data.zone.size,
                    "gravity": input_data.zone.gravity,
                    "chaos": input_data.zone.chaos,
                    "stability": input_data.zone.stability,
                    "population": input_data.zone.population,
                    "civilization_level": input_data.zone.civilization_level,
                }
                if input_data.zone
                else None
            ),
            "global_gravity_base": input_data.global_gravity_base,
            "global_chaos_factor": input_data.global_chaos_factor,
        }
        raw = self._call_go("ComputePhysics", json.dumps(payload))
        return self._parse_physics_output(raw)

    async def get_terrain(self, physics_output: PhysicsOutput) -> TerrainParams:
        """Delegate to Go GetTerrain via JSON."""
        if not self._available:
            raise RuntimeError(
                f"GoPhysicsWorker not available: {self._load_error}"
            )
        raw = self._call_go("GetTerrain", json.dumps(self._output_to_dict(physics_output)))
        data = json.loads(raw)
        return TerrainParams(**data)

    async def get_phenomena(self, physics_output: PhysicsOutput) -> list[CosmicPhenomenon]:
        """Delegate to Go GetPhenomena via JSON."""
        if not self._available:
            raise RuntimeError(
                f"GoPhysicsWorker not available: {self._load_error}"
            )
        raw = self._call_go("GetPhenomena", json.dumps(self._output_to_dict(physics_output)))
        data = json.loads(raw)
        return [CosmicPhenomenon(**p) for p in data]

    async def reset(self) -> None:
        """Reset the Go physics engine state."""
        if self._available:
            self._lib.ResetPhysics()
        logger.info("GoPhysicsWorker: reset")

    # ─── Internal helpers ────────────────────────────────────

    def _output_to_dict(self, out: PhysicsOutput) -> dict:
        """Serialize a PhysicsOutput for JSON transport to Go."""
        return {
            "gravity": out.gravity,
            "chaos": out.chaos,
            "stability": out.stability,
            "expansion_rate": out.expansion_rate,
            "complexity": out.complexity,
            "temperature": out.temperature,
            "emotion": out.emotion,
            "terrain": {
                "height": out.terrain.height,
                "roughness": out.terrain.roughness,
                "density": out.terrain.density,
                "expansion": out.terrain.expansion,
                "color_intensity": out.terrain.color_intensity,
            },
            "processing_time_ms": out.processing_time_ms,
        }

    def _parse_physics_output(self, raw: str) -> PhysicsOutput:
        """Deserialize a PhysicsOutput from the Go JSON response."""
        data = json.loads(raw)
        terrain_data = data.pop("terrain", {})
        phenomena_data = data.pop("phenomena", [])
        return PhysicsOutput(
            **data,
            terrain=TerrainParams(**terrain_data),
            phenomena=[CosmicPhenomenon(**p) for p in phenomena_data],
        )
