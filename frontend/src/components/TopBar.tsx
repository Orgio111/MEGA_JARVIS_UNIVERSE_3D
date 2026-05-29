import { Cpu, Globe, Database, Terminal, Sparkles, Layers } from 'lucide-react'
import { useSwarmStore } from '../state/useSwarmStore'

const panels = [
  { id: 'universe' as const, label: 'Universe', icon: Globe },
  { id: 'world' as const, label: 'World', icon: Layers },
  { id: 'agents' as const, label: 'Agents', icon: Cpu },
  { id: 'memory' as const, label: 'Memory', icon: Database },
  { id: 'logs' as const, label: 'Logs', icon: Terminal },
]

interface TopBarProps {
  activePanel: string
  onPanelChange: (panel: 'universe' | 'world' | 'agents' | 'memory' | 'logs') => void
}

export function TopBar({ activePanel, onPanelChange }: TopBarProps) {
  const { agents, universe } = useSwarmStore()

  return (
    <header className="h-14 glass-panel rounded-none border-t-0 border-x-0 flex items-center justify-between px-4">
      {/* Logo */}
      <div className="flex items-center gap-3">
        <Sparkles className="w-5 h-5 text-jarvis-accent" />
        <h1 className="text-sm font-semibold tracking-wider uppercase">
          <span className="text-jarvis-accent">Jarvis</span>{' '}
          <span className="text-jarvis-dim font-normal">God OS</span>
        </h1>
      </div>

      {/* Navigation */}
      <nav className="flex items-center gap-1">
        {panels.map((panel) => {
          const Icon = panel.icon
          return (
            <button
              key={panel.id}
              onClick={() => onPanelChange(panel.id)}
              className={`
                flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium
                transition-all duration-200
                ${activePanel === panel.id
                  ? 'bg-jarvis-accent/10 text-jarvis-accent border border-jarvis-accent/30'
                  : 'text-jarvis-dim hover:text-jarvis-text hover:bg-jarvis-surface/50'
                }
              `}
            >
              <Icon className="w-3.5 h-3.5" />
              {panel.label}
            </button>
          )
        })}
      </nav>

      {/* Stats */}
      <div className="flex items-center gap-4 text-xs font-mono text-jarvis-dim">
        <span>{agents.length} agents</span>
        <span>🌌 {universe.emotion}</span>
        <span>⚡ {universe.simulation_speed}x</span>
      </div>
    </header>
  )
}
