# 🌌 Jarvis-Friday Swarm v5

> **Self-Evolving Artificial Universe Operating System**

A multi-agent AI system that combines autonomous swarm intelligence, memory-driven physics, 3D universe simulation, self-healing infrastructure, and civilization evolution into a single living AI OS.

---

## 🧠 System Architecture

```
                    ┌──────────────────────┐
                    │   USER / GOD UI      │
                    └─────────┬────────────┘
                              ↓
              ┌────────────────────────────┐
              │     GOD AGENT (Meta AI)    │
              └─────────┬──────────────────┘
                        ↓
     ┌────────────────────────────────────────┐
     │         SWARM INTELLIGENCE             │
     │  Planner → Agents → Executor → Eval   │
     └────────────┬───────────────────────────┘
                  ↓
     ┌────────────────────────────────────────┐
     │     MEMORY PHYSICS ENGINE (Qdrant)     │
     │   Memory → Gravity → Topology → World  │
     └────────────┬───────────────────────────┘
                  ↓
     ┌────────────────────────────────────────┐
     │        3D UNIVERSE (Three.js)          │
     │   Agents | Terrain | Civilization     │
     └────────────┬───────────────────────────┘
                  ↓
           SELF-EVOLVING SYSTEM
```

## 🔥 Core Features

### 🧠 Swarm AI OS Kernel
- **LangGraph-style orchestration** — multi-step reasoning and task decomposition
- **Planner Agent** — breaks down user tasks into executable steps
- **Specialist Agents** — coder, browser, system, research agents with distinct roles
- **Competitive Swarm Mode** — multiple agents compete on the same task, best result wins
- **Self-Improvement Loop** — evaluates results, refines prompts, retries intelligently

### 🤖 Devin-Style Coding Agent
- Full code generation and review
- Multi-file editing capability
- Debug loop with self-correction
- Memory of successful coding patterns

### 🌌 3D Universe Simulation
- **Three.js / react-three-fiber** — real-time 3D rendering
- **Agent visualization** — spheres with emotion-driven colors and behaviors
- **Memory terrain** — terrain deforms based on memory patterns
- **Cosmic phenomena** — galaxies, black holes, nebulae reacting to system state

### 🎭 AI Emotion System
- Joy (green glow) — on success
- Fear (red jitter) — on failure
- Focus (blue orbit) — during complex tasks
- Curiosity (purple spiral) — during exploration
- Calm (white float) — idle state

### 🧠 Memory-Driven Physics
- **Qdrant vector database** — persistent semantic memory
- Success patterns — stored and promoted
- Failures — stored for learning
- Memory → Gravity → Terrain topology

### 🏙 Civilization Simulation
- Agents = citizens with roles
- Tasks = economy growth
- Success → population growth → cities
- Technology levels and eras
- Collapse mechanics for failure cycles

### 🔁 Self-Healing CI/CD
- AI diagnoses pipeline failures
- Generates fixes automatically
- Retries with improved strategy
- Learns from past failures

### 🧬 Self-Replication Engine
- Clone entire system to new instances
- Configuration mutation for diversity
- Load-based replication triggers
- Distributed AI civilization growth

### 👑 God Agent Control Panel
- System assessment
- Agent evolution controls
- Universe spawning/reset
- System optimization commands

---

## ⚙️ Tech Stack

### Backend
| Component       | Technology                                      |
| --------------- | ----------------------------------------------- |
| API Server      | FastAPI + Uvicorn                               |
| AI Brain        | NVIDIA NIM API (Llama 3.1 70B)                  |
| Orchestration   | LangGraph-style state machine                   |
| Vector Memory   | Qdrant                                          |
| Queue/Events    | Redis                                           |
| Async Workers   | asyncio                                         |

### Frontend
| Component       | Technology                                      |
| --------------- | ----------------------------------------------- |
| Framework       | React 18 + TypeScript                           |
| Build Tool      | Vite                                            |
| Styling         | TailwindCSS                                     |
| 3D Engine       | Three.js + @react-three/fiber + drei            |
| State Mgmt      | Zustand                                         |
| Real-time       | WebSocket                                       |
| Animations      | Framer Motion                                   |

### Infrastructure
| Component       | Technology                                      |
| --------------- | ----------------------------------------------- |
| Container       | Docker + Docker Compose                         |
| Desktop Shell   | Tauri (optional)                                |

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
# Backend
cd backend
pip install -r requirements.txt

# Frontend
cd frontend
npm install
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your NVIDIA NIM API key
```

### 3. Run (Development)

```bash
# Terminal 1 — Backend
cd backend
uvicorn app.main:app --reload

# Terminal 2 — Frontend
cd frontend
npm run dev
```

### 4. Run (Docker)

```bash
docker compose -f infra/docker-compose.yml up --build
```

### 5. Open UI

```
http://localhost:3000
```

---

## 🧩 Project Structure

```
jarvis-friday-swarm-v5/
│
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point
│   │   ├── config.py                # Central configuration
│   │   ├── api/
│   │   │   ├── routes.py            # REST API endpoints
│   │   │   └── websocket.py         # WebSocket handler
│   │   ├── core/
│   │   │   ├── swarm_engine.py      # Core swarm execution
│   │   │   ├── planner.py           # Task planner
│   │   │   ├── evaluator.py         # Result scoring
│   │   │   ├── self_improve.py      # Self-improvement loop
│   │   │   └── god_agent.py         # Meta-controller
│   │   ├── agents/
│   │   │   ├── coder.py             # Coding agent
│   │   │   ├── browser.py           # Web browsing agent
│   │   │   ├── system.py            # OS control agent
│   │   │   └── research.py          # Research agent
│   │   ├── llm/
│   │   │   └── nim_client.py        # NVIDIA NIM client
│   │   ├── memory/
│   │   │   └── qdrant_client.py     # Qdrant memory system
│   │   ├── healing/
│   │   │   └── cicd_self_heal.py    # Self-healing CI/CD
│   │   ├── replication/
│   │   │   └── clone_engine.py      # Self-replication
│   │   ├── universe/
│   │   │   ├── physics_engine.py    # Memory → physics
│   │   │   └── civilization_engine.py
│   │   └── workers/
│   │       └── worker.py            # Async task worker
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx                  # Main app with 4-panel layout
│   │   ├── main.tsx                 # Entry point
│   │   ├── index.css                # Tailwind styles
│   │   ├── state/
│   │   │   └── useSwarmStore.ts     # Zustand state management
│   │   ├── hooks/
│   │   │   └── useSwarmSocket.ts    # WebSocket hook
│   │   └── components/
│   │       ├── TopBar.tsx           # Navigation bar
│   │       ├── Universe3D.tsx       # Three.js 3D universe
│   │       ├── GodPanel.tsx         # Control panel
│   │       ├── SwarmStream.tsx      # Agent activity stream
│   │       └── MemoryDashboard.tsx  # Memory explorer
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
│
├── infra/
│   ├── docker-compose.yml           # Full stack deployment
│   └── redis.conf                   # Redis configuration
│
├── .env.example
├── .gitignore
└── README.md
```

---

## 🔌 API Endpoints

### Swarm Execution
| Method | Endpoint                 | Description              |
| ------ | ------------------------ | ------------------------ |
| POST   | `/api/swarm/run`         | Execute a task via swarm |
| POST   | `/api/swarm/stop`        | Stop all agents          |

### God Agent
| Method | Endpoint                 | Description              |
| ------ | ------------------------ | ------------------------ |
| POST   | `/api/god/command`       | Send god-level command   |
| GET    | `/api/god/status`        | Get system assessment    |

### Memory
| Method | Endpoint                 | Description              |
| ------ | ------------------------ | ------------------------ |
| GET    | `/api/memory/search`     | Search memories          |
| GET    | `/api/memory/stats`      | Memory statistics        |

### Universe
| Method | Endpoint                 | Description              |
| ------ | ------------------------ | ------------------------ |
| GET    | `/api/universe/state`    | Current universe state   |
| GET    | `/api/universe/civilization` | Civilization state  |
| POST   | `/api/universe/reset`    | Reset universe           |

### WebSocket
| Endpoint | Description                           |
| -------- | ------------------------------------- |
| `/ws`    | Real-time streaming of swarm events   |

---

## 🧠 NVIDIA NIM Setup

1. Get an API key from [NVIDIA NIM](https://build.nvidia.com/models)
2. Set it in your `.env`:
   ```
   NVIDIA_API_KEY=nvapi-your-key-here
   ```
3. The system uses `meta/llama-3.1-70b-instruct` by default

The system works without an API key (uses fallback responses), but full intelligence requires the NIM connection.

---

## 🌌 System States

The universe evolves based on system activity:

| Memory Pattern     | World Effect                   |
| ------------------ | ------------------------------ |
| High success       | Smooth terrain, stable gravity |
| High failure       | Chaotic spikes, black holes    |
| Active learning    | Expanding space, new dimensions |
| Repetitive success | Civilization structures form   |
| Low activity       | Empty void, cold temperature   |

---

## 🚀 Development Roadmap

- [x] Project scaffold & architecture
- [x] Backend: FastAPI + WebSocket + Config
- [x] Backend: NVIDIA NIM client
- [x] Backend: Qdrant memory system
- [x] Backend: Agent system (coder, browser, system, research)
- [x] Backend: Swarm engine with self-improvement
- [x] Backend: CI/CD self-healing
- [x] Backend: Self-replication engine
- [x] Backend: God agent meta-controller
- [x] Backend: Universe physics engine
- [x] Backend: Civilization simulation
- [x] Frontend: React + Vite + Tailwind scaffold
- [x] Frontend: 3D universe (Three.js)
- [x] Frontend: God control panel
- [x] Frontend: Agent visualization
- [x] Frontend: Memory dashboard
- [x] Infrastructure: Docker Compose
- [ ] GitHub Actions self-healing CI
- [ ] Production Tauri desktop app
- [ ] Multi-node swarm distribution
- [ ] LLM-based evaluator (instead of heuristic)
- [ ] Real browser automation (Playwright)
- [ ] Voice integration (Whisper + Piper)
- [ ] Kubernetes deployment

---

## 📜 License

MIT License — see [LICENSE](LICENSE)

---

<p align="center">
  <b>Jarvis-Friday Swarm v5</b> — <i>Self-Evolving Artificial Universe Operating System</i>
</p>
