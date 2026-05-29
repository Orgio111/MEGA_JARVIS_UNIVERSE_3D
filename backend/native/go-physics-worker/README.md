# Go Physics Worker

A high-performance physics engine worker written in Go, callable from Python
via a ctypes bridge (`app/native/go_physics_bridge.py`).

## Build

```bash
# Windows
go build -buildmode=c-shared -o physics.dll .

# Linux / macOS
go build -buildmode=c-shared -o libphysics.so .
# or
go build -buildmode=c-shared -o libphysics.dylib .
```

This produces:
- `physics.dll` / `libphysics.so` — The shared library
- `physics.h` — C header (not needed by Python ctypes)

## Architecture

The Go module exports C-compatible functions that accept and return JSON strings:

| C Export | Input | Output | Description |
|----------|-------|--------|-------------|
| `ComputePhysics` | JSON `PhysicsInput` | JSON `PhysicsOutput` | Main physics computation |
| `GetTerrain` | JSON `PhysicsOutput` | JSON `TerrainParams` | Derive terrain parameters |
| `GetPhenomena` | JSON `PhysicsOutput` | JSON `[CosmicPhenomenon]` | Generate cosmic events |
| `ResetPhysics` | — | — | Reset internal state |
| `GetStateJSON` | — | JSON state | Debugging / health check |

Thread safety is handled via `sync.Mutex` inside the state struct.

## Known Issue: Windows c-shared DLL Loading

On some Windows environments, Go's `-buildmode=c-shared` produces DLLs that
cannot be loaded by Python's `ctypes.CDLL` due to a CRT (C Runtime) mismatch
between the Go toolchain and the Python interpreter, resulting in:

```
WinError 193: %1 is not a valid Win32 application
```

**Workarounds:**
1. Use the **Python fallback** (`PhysicsFallbackWorker`) — registered automatically
2. Build on **Linux or WSL** where `.so` loading works reliably
3. Pass the library through a **standalone gRPC server** instead of ctypes
