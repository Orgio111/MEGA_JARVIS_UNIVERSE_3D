import { create } from 'zustand'

export interface Agent {
  id: string
  role: string
  status: 'idle' | 'running' | 'success' | 'failed' | 'spawned'
  score: number
  energy: number
  emotion: string
  current_task: string
  position: { x: number; y: number; z: number }
}

export interface Log {
  timestamp: string
  level: 'info' | 'warn' | 'error' | 'success'
  message: string
  response?: string  // Full AI response text (not truncated)
  taskName?: string  // Original task name for reference
  score?: number     // Optional score for task_complete logs
}

export interface Memory {
  task: string
  result: string
  score: number
  metadata?: Record<string, unknown>
}

export interface UniverseZone {
  id: string
  name: string
  zone_type: string
  position: [number, number, number]
  size: number
  gravity: number
  chaos: number
  stability: number
  population: number
  civilization_level: number
  discovered: boolean
  color: string
}

export interface CivilizationInteraction {
  zone_a_id: string
  zone_b_id: string
  interaction_type: string
  description: string
  impact: Record<string, Record<string, unknown>>
  tick: number
}

export interface UniverseState {
  gravity: number
  chaos: number
  stability: number
  expansion_rate: number
  complexity: number
  temperature: number
  age: number
  emotion: string
  civilizations: number
  zone_count: number
  simulation_speed: number
  terrain: {
    height: number
    roughness: number
    density: number
    expansion: number
    color_intensity: number
  }
  phenomena: Array<{
    type: string
    intensity: number
    position: [number, number, number]
  }>
}

export interface CivilizationState {
  population: number
  economy: number
  stability: number
  culture_score: number
  cities: number
  technology_level: number
  collapse_risk: boolean
  era: string
}

interface SwarmStore {
  // Connection
  isConnected: boolean
  setConnected: (connected: boolean) => void

  // Agents
  agents: Agent[]
  updateAgent: (data: Partial<Agent> & { agent_id: string }) => void
  removeAgent: (id: string) => void

  // Logs
  logs: Log[]
  addLog: (log: Log) => void

  // Memories
  memories: Memory[]
  setMemories: (memories: Memory[]) => void

  // Universe
  universe: UniverseState
  updateUniverse: (state: Partial<UniverseState>) => void

  // Civilization
  civilization: CivilizationState
  updateCivilization: (state: Partial<CivilizationState>) => void

  // Zones & Interactions (Living World)
  zones: UniverseZone[]
  setZones: (zones: UniverseZone[]) => void
  interactions: CivilizationInteraction[]
  setInteractions: (interactions: CivilizationInteraction[]) => void

  // God Commands
  lastCommandResult: string | null
  setCommandResult: (result: string) => void

  // Living World Actions
  setSimulationSpeed: (speed: number) => void
  setTimelineTick: (tick: number) => void
  resetUniverse: () => void
  godMutationControls: (property: string, value: number) => void
  chaosExperiment: (action: string, target: string) => void
}

export const useSwarmStore = create<SwarmStore>((set) => ({
  // Connection
  isConnected: false,
  setConnected: (connected) => set({ isConnected: connected }),

  // Agents
  agents: [],
  updateAgent: (data) =>
    set((state) => {
      const existing = state.agents.find((a) => a.id === data.agent_id)
      if (existing) {
        return {
          agents: state.agents.map((a) =>
            a.id === data.agent_id
              ? { ...a, ...data, id: data.agent_id }
              : a
          ),
        }
      }
      return {
        agents: [
          ...state.agents,
          {
            id: data.agent_id,
            role: data.role || 'general',
            status: data.status as Agent['status'] || 'idle',
            score: data.score || 0,
            energy: data.energy || 1,
            emotion: data.emotion || 'calm',
            current_task: data.current_task || '',
            position: data.position || { x: 0, y: 0, z: 0 },
          },
        ],
      }
    }),
  removeAgent: (id) =>
    set((state) => ({
      agents: state.agents.filter((a) => a.id !== id),
    })),

  // Logs (capped at 200 to prevent DOM bloat)
  logs: [],
  addLog: (log) =>
    set((state) => ({
      logs: [...state.logs.slice(-199), log],
    })),

  // Memories
  memories: [],
  setMemories: (memories) => set({ memories }),

  // Universe
  universe: {
    gravity: 0.01,
    chaos: 0.05,
    stability: 1.0,
    expansion_rate: 0.01,
    complexity: 0.5,
    temperature: 0.7,
    age: 0,
    emotion: 'calm',
    civilizations: 0,
    zone_count: 4,
    simulation_speed: 1,
    terrain: { height: 0, roughness: 0, density: 0, expansion: 0, color_intensity: 0 },
    phenomena: [],
  },
  updateUniverse: (state) =>
    set((s) => ({
      universe: { ...s.universe, ...state },
    })),

  // Civilization
  civilization: {
    population: 0,
    economy: 0,
    stability: 1,
    culture_score: 0,
    cities: 0,
    technology_level: 1,
    collapse_risk: false,
    era: 'Information Age',
  },
  updateCivilization: (state) =>
    set((s) => ({
      civilization: { ...s.civilization, ...state },
    })),

  // Zones & Interactions
  zones: [],
  setZones: (zones) => set({ zones }),
  interactions: [],
  setInteractions: (interactions) => set({ interactions }),

  // God Commands
  lastCommandResult: null,
  setCommandResult: (result) => set({ lastCommandResult: result }),

  // Living World Actions
  setSimulationSpeed: (speed) => {
    set((state) => ({
      universe: { ...state.universe, simulation_speed: speed },
    }))
    // Try to send WebSocket command
    try {
      const ws = (window as any).__swarm_ws
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: 'set_simulation_speed',
          payload: { speed },
        }))
      }
    } catch {}
  },

  setTimelineTick: (_tick) => {
    // Future: replay universe state at tick
  },

  resetUniverse: () => {
    try {
      const ws = (window as any).__swarm_ws
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'reset_universe' }))
      }
    } catch {}
  },

  godMutationControls: (property, value) => {
    try {
      const ws = (window as any).__swarm_ws
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: 'universe_mutate',
          payload: { property, value },
        }))
      }
    } catch {}
  },

  chaosExperiment: (action, target) => {
    try {
      const ws = (window as any).__swarm_ws
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
          type: 'chaos_control',
          payload: { action, target },
        }))
      }
    } catch {}
  },
}))
