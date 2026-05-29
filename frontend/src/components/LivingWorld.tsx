import { useState, useMemo } from 'react'
import {
  Globe, Play, Pause, SkipBack, SkipForward, Sliders,
  Layers, TowerControl, Orbit, Map, Timer,
  Swords, Handshake, Merge, ArrowUp,
} from 'lucide-react'
import { useSwarmStore, type UniverseZone, type CivilizationInteraction } from '../state/useSwarmStore'

// ─── Zone Card ──────────────────────────────────────────────

function ZoneCard({ zone }: { zone: UniverseZone }) {
  const zoneColors: Record<string, string> = {
    core: 'border-jarvis-accent/50 text-jarvis-accent',
    wild: 'border-jarvis-danger/50 text-jarvis-danger',
    void: 'border-jarvis-dim/50 text-jarvis-dim',
    nexus: 'border-jarvis-purple/50 text-jarvis-purple',
    ruins: 'border-jarvis-warning/50 text-jarvis-warning',
    birth: 'border-jarvis-success/50 text-jarvis-success',
  }

  return (
    <div className={`glass-panel p-3 border-l-4 ${zoneColors[zone.zone_type] || 'border-jarvis-border'}`}>
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium">{zone.name}</span>
        <span className="text-[10px] font-mono uppercase opacity-60">{zone.zone_type}</span>
      </div>
      <div className="grid grid-cols-2 gap-1 text-[10px] font-mono text-jarvis-dim">
        <span>Gravity: {zone.gravity.toFixed(3)}</span>
        <span>Chaos: {(zone.chaos * 100).toFixed(0)}%</span>
        <span>Stability: {(zone.stability * 100).toFixed(0)}%</span>
        <span>Population: {zone.population}</span>
        <span>Level: {zone.civilization_level}</span>
        <span>Size: {zone.size.toFixed(0)}</span>
      </div>
    </div>
  )
}

// ─── Interaction Timeline ──────────────────────────────────

function InteractionTimeline({ interactions }: { interactions: CivilizationInteraction[] }) {
  const icons: Record<string, React.ComponentType<{ className?: string }>> = {
    trade: Handshake,
    war: Swords,
    merge: Merge,
    explore: ArrowUp,
    aid: Handshake,
  }

  const colors: Record<string, string> = {
    trade: 'text-jarvis-success',
    war: 'text-jarvis-danger',
    merge: 'text-jarvis-purple',
    explore: 'text-jarvis-accent',
    aid: 'text-jarvis-warning',
  }

  return (
    <div className="space-y-2 max-h-60 overflow-auto">
      {interactions.length === 0 ? (
        <p className="text-xs text-jarvis-dim text-center py-4">No interactions yet</p>
      ) : (
        interactions.map((interaction, i) => {
          const Icon = icons[interaction.interaction_type] || Handshake
          return (
            <div key={i} className="flex items-start gap-2 text-xs">
              <Icon className={`w-3.5 h-3.5 mt-0.5 ${colors[interaction.interaction_type] || 'text-jarvis-dim'}`} />
              <div>
                <p className="text-jarvis-text">{interaction.description}</p>
                <p className="text-[10px] text-jarvis-dim">
                  Tick {interaction.tick} · {
                    Object.entries(interaction.impact).map(([zone, effects]) =>
                      `${zone.slice(0, 8)}: ${Object.entries(effects as Record<string, unknown>).map(([k, v]) => `${k}=${v}`).join(', ')}`
                    ).join(' | ')
                  }
                </p>
              </div>
            </div>
          )
        })
      )}
    </div>
  )
}

// ─── Simulation Controls ───────────────────────────────────

function SimulationControls() {
  const { universe, setSimulationSpeed } = useSwarmStore()
  const speed = universe.simulation_speed || 1

  return (
    <div className="glass-panel p-3">
      <h3 className="text-xs font-medium text-jarvis-text mb-2 flex items-center gap-2">
        <Timer className="w-3.5 h-3.5 text-jarvis-accent" />
        Simulation Controls
      </h3>
      <div className="flex items-center gap-2">
        <button
          onClick={() => setSimulationSpeed(0)}
          className={`p-1.5 rounded ${speed === 0 ? 'bg-jarvis-accent/10 text-jarvis-accent' : 'text-jarvis-dim hover:text-jarvis-text'}`}
          title="Pause"
        >
          <Pause className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setSimulationSpeed(1)}
          className={`p-1.5 rounded ${speed === 1 ? 'bg-jarvis-accent/10 text-jarvis-accent' : 'text-jarvis-dim hover:text-jarvis-text'}`}
          title="1x Speed"
        >
          <Play className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setSimulationSpeed(2)}
          className={`p-1.5 rounded ${speed === 2 ? 'bg-jarvis-accent/10 text-jarvis-accent' : 'text-jarvis-dim hover:text-jarvis-text'}`}
          title="2x Speed"
        >
          <SkipForward className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setSimulationSpeed(5)}
          className={`p-1.5 rounded ${speed === 5 ? 'bg-jarvis-accent/10 text-jarvis-accent' : 'text-jarvis-dim hover:text-jarvis-text'}`}
          title="5x Speed"
        >
          <SkipForward className="w-3.5 h-3.5" />
        </button>
        <span className="text-[10px] text-jarvis-dim ml-auto font-mono">
          {speed}x
        </span>
      </div>
      {/* Speed slider */}
      <div className="mt-2">
        <input
          type="range"
          min={0}
          max={10}
          step={0.5}
          value={speed}
          onChange={(e) => setSimulationSpeed(parseFloat(e.target.value))}
          className="w-full h-1 rounded-full appearance-none bg-jarvis-border
                     accent-jarvis-accent cursor-pointer"
        />
      </div>
    </div>
  )
}

// ─── Physics Overlay ───────────────────────────────────────

function PhysicsOverlay() {
  const { universe } = useSwarmStore()

  const physicsItems = [
    { label: 'Gravity', value: universe.gravity.toFixed(3), color: 'text-jarvis-accent' },
    { label: 'Chaos', value: `${(universe.chaos * 100).toFixed(0)}%`, color: 'text-jarvis-danger' },
    { label: 'Stability', value: `${(universe.stability * 100).toFixed(0)}%`, color: 'text-jarvis-success' },
    { label: 'Expansion', value: `${(universe.expansion_rate * 100).toFixed(1)}%`, color: 'text-jarvis-purple' },
    { label: 'Temperature', value: `${(universe.temperature * 100).toFixed(0)}°`, color: universe.temperature > 0.6 ? 'text-jarvis-warning' : 'text-jarvis-accent' },
    { label: 'Complexity', value: `${(universe.complexity * 100).toFixed(0)}%`, color: 'text-jarvis-purple' },
  ]

  return (
    <div className="glass-panel p-3">
      <h3 className="text-xs font-medium text-jarvis-text mb-2 flex items-center gap-2">
        <Orbit className="w-3.5 h-3.5 text-jarvis-accent" />
        Physics
      </h3>
      <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
        {physicsItems.map((item) => (
          <div key={item.label} className="flex justify-between">
            <span className="text-jarvis-dim">{item.label}</span>
            <span className={item.color}>{item.value}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ─── God Mutation Controls ─────────────────────────────────

function GodMutationControls() {
  const { godMutationControls } = useSwarmStore()
  const [selectedProperty, setSelectedProperty] = useState('gravity')
  const [mutationValue, setMutationValue] = useState(0)

  return (
    <div className="glass-panel p-3">
      <h3 className="text-xs font-medium text-jarvis-text mb-2 flex items-center gap-2">
        <TowerControl className="w-3.5 h-3.5 text-jarvis-warning" />
        God Mutation Controls
      </h3>
      <div className="space-y-2">
        <select
          value={selectedProperty}
          onChange={(e) => setSelectedProperty(e.target.value)}
          className="w-full bg-jarvis-bg border border-jarvis-border rounded px-2 py-1
                     text-xs text-jarvis-text focus:outline-none focus:border-jarvis-accent"
        >
          <option value="gravity">Gravity</option>
          <option value="chaos">Chaos</option>
          <option value="stability">Stability</option>
          <option value="expansion_rate">Expansion Rate</option>
          <option value="temperature">Temperature</option>
        </select>

        <div className="flex items-center gap-2">
          <input
            type="range"
            min={-0.5}
            max={0.5}
            step={0.01}
            value={mutationValue}
            onChange={(e) => setMutationValue(parseFloat(e.target.value))}
            className="flex-1 h-1 rounded-full appearance-none bg-jarvis-border
                       accent-jarvis-warning cursor-pointer"
          />
          <span className="text-[10px] font-mono text-jarvis-dim w-10 text-right">
            {mutationValue > 0 ? '+' : ''}{mutationValue.toFixed(2)}
          </span>
        </div>

        <div className="flex gap-2">
          <button
            onClick={() => godMutationControls(selectedProperty, mutationValue)}
            className="flex-1 py-1.5 rounded-lg bg-jarvis-warning/10 border border-jarvis-warning/30
                       text-jarvis-warning text-xs hover:bg-jarvis-warning/20 transition-all"
          >
            Apply Mutation
          </button>
          <button
            onClick={() => useSwarmStore.getState().resetUniverse()}
            className="py-1.5 px-3 rounded-lg bg-jarvis-danger/10 border border-jarvis-danger/30
                       text-jarvis-danger text-xs hover:bg-jarvis-danger/20 transition-all"
          >
            Reset
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Timeline Slider ───────────────────────────────────────

function TimelineSlider() {
  const { universe, setTimelineTick } = useSwarmStore()
  const [timelinePosition, setTimelinePosition] = useState(0)
  const maxTicks = universe.age || 100

  return (
    <div className="glass-panel p-3">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-xs font-medium text-jarvis-text flex items-center gap-2">
          <Map className="w-3.5 h-3.5 text-jarvis-accent" />
          Timeline
        </h3>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setTimelinePosition(0)}
            className="p-1 rounded text-jarvis-dim hover:text-jarvis-text"
          >
            <SkipBack className="w-3 h-3" />
          </button>
          <button
            onClick={() => setTimelinePosition(maxTicks)}
            className="p-1 rounded text-jarvis-dim hover:text-jarvis-text"
          >
            <SkipForward className="w-3 h-3" />
          </button>
        </div>
      </div>
      <input
        type="range"
        min={0}
        max={maxTicks}
        step={1}
        value={timelinePosition}
        onChange={(e) => {
          setTimelinePosition(parseInt(e.target.value))
          setTimelineTick(parseInt(e.target.value))
        }}
        className="w-full h-1 rounded-full appearance-none bg-jarvis-border
                   accent-jarvis-accent cursor-pointer"
      />
      <div className="flex justify-between text-[10px] text-jarvis-dim font-mono mt-1">
        <span>Tick 0</span>
        <span>Tick {timelinePosition}</span>
        <span>Tick {maxTicks}</span>
      </div>
    </div>
  )
}

// ─── Zone Map View ─────────────────────────────────────────

function ZoneMapView() {
  const { zones } = useSwarmStore()

  return (
    <div className="glass-panel p-3 col-span-2">
      <h3 className="text-xs font-medium text-jarvis-text mb-2 flex items-center gap-2">
        <Globe className="w-3.5 h-3.5 text-jarvis-accent" />
        Universe Zones
      </h3>
      <div className="grid grid-cols-2 gap-2">
        {zones.length === 0 ? (
          <div className="col-span-2 text-center py-6">
            <p className="text-xs text-jarvis-dim">No zones discovered yet</p>
          </div>
        ) : (
          zones.map((zone) => (
            <ZoneCard key={zone.id} zone={zone} />
          ))
        )}
      </div>
    </div>
  )
}

// ─── Main Living World Component ────────────────────────────

export function LivingWorld() {
  const [activeView, setActiveView] = useState<'simulation' | 'zones' | 'timeline'>('simulation')
  const { universe, civilization, interactions } = useSwarmStore()

  const views = [
    { id: 'simulation' as const, label: 'Simulation', icon: Sliders },
    { id: 'zones' as const, label: 'Zones', icon: Layers },
    { id: 'timeline' as const, label: 'Timeline', icon: Map },
  ]

  return (
    <div className="p-6 h-full overflow-auto">
      <h2 className="text-lg font-semibold text-jarvis-accent mb-4 flex items-center gap-2">
        <Globe className="w-5 h-5" />
        Living Universe
      </h2>

      {/* Universe Stats Bar */}
      <div className="grid grid-cols-4 gap-3 mb-4">
        <div className="glass-panel p-2 text-center">
          <p className="text-[10px] text-jarvis-dim">Tick</p>
          <p className="text-lg font-bold font-mono text-jarvis-accent">{universe.age || 0}</p>
        </div>
        <div className="glass-panel p-2 text-center">
          <p className="text-[10px] text-jarvis-dim">Zones</p>
          <p className="text-lg font-bold font-mono text-jarvis-accent">{universe.zone_count || 0}</p>
        </div>
        <div className="glass-panel p-2 text-center">
          <p className="text-[10px] text-jarvis-dim">Interactions</p>
          <p className="text-lg font-bold font-mono text-jarvis-accent">{(interactions || []).length}</p>
        </div>
        <div className="glass-panel p-2 text-center">
          <p className="text-[10px] text-jarvis-dim">Speed</p>
          <p className="text-lg font-bold font-mono text-jarvis-accent">{universe.simulation_speed || 1}x</p>
        </div>
      </div>

      {/* View Tabs */}
      <div className="flex gap-2 mb-4">
        {views.map((view) => {
          const Icon = view.icon
          return (
            <button
              key={view.id}
              onClick={() => setActiveView(view.id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs transition-all
                ${activeView === view.id
                  ? 'bg-jarvis-accent/10 text-jarvis-accent border border-jarvis-accent/30'
                  : 'text-jarvis-dim hover:text-jarvis-text border border-transparent'
                }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {view.label}
            </button>
          )
        })}
      </div>

      {/* Content Panels */}
      <div className="grid grid-cols-2 gap-3">
        {activeView === 'simulation' && (
          <>
            <SimulationControls />
            <PhysicsOverlay />
            <GodMutationControls />
            <div className="glass-panel p-3">
              <h3 className="text-xs font-medium text-jarvis-text mb-2">Recent Interactions</h3>
              <InteractionTimeline interactions={(interactions || []).slice(-10)} />
            </div>
          </>
        )}

        {activeView === 'zones' && (
          <div className="col-span-2">
            <ZoneMapView />
          </div>
        )}

        {activeView === 'timeline' && (
          <div className="col-span-2">
            <TimelineSlider />
            <div className="mt-3 glass-panel p-3">
              <h3 className="text-xs font-medium text-jarvis-text mb-2">Full Interaction History</h3>
              <InteractionTimeline interactions={interactions || []} />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
