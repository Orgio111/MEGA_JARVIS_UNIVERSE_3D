import { useState, useEffect } from 'react'
import {
  Search, Brain, TrendingUp, AlertTriangle, CheckCircle,
  Clock, BarChart3,
} from 'lucide-react'
import { useSwarmStore } from '../state/useSwarmStore'

export function MemoryDashboard() {
  const { memories, setMemories, civilization, universe } = useSwarmStore()
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedFilter, setSelectedFilter] = useState<'all' | 'success' | 'failure'>('all')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    // Fetch memories from API
    fetch(`/api/memory/search?q=${searchQuery}&limit=20`)
      .then((r) => r.json())
      .then((data) => setMemories(data.results || []))
      .catch(() => {
        // Use local mock data if API unavailable
        setMemories([
          { task: 'Build API endpoint', result: 'Successfully implemented', score: 92 },
          { task: 'Research AI patterns', result: 'Found 3 key patterns', score: 85 },
          { task: 'Debug memory leak', result: 'Fixed in v2.1', score: 78 },
        ])
      })
  }, [searchQuery])

  return (
    <div className="p-6 h-full overflow-auto">
      <h2 className="text-lg font-semibold text-jarvis-accent mb-4">Memory & Analysis</h2>

      {/* Stats Grid */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <StatCard
          icon={Brain}
          label="Total Memories"
          value={(memories.length || 0).toString()}
          color="text-jarvis-purple"
        />
        <StatCard
          icon={TrendingUp}
          label="Civilization Score"
          value={civilization.culture_score.toFixed(0)}
          color="text-jarvis-success"
        />
        <StatCard
          icon={AlertTriangle}
          label="Chaos Level"
          value={`${(universe.chaos * 100).toFixed(0)}%`}
          color="text-jarvis-danger"
        />
        <StatCard
          icon={BarChart3}
          label="Tech Level"
          value={`Lv.${civilization.technology_level}`}
          color="text-jarvis-accent"
        />
      </div>

      {/* Search */}
      <div className="relative mb-6">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-jarvis-dim" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search memories..."
          className="w-full bg-jarvis-bg border border-jarvis-border rounded-xl pl-10 pr-4 py-2.5
                     text-sm text-jarvis-text placeholder-jarvis-dim
                     focus:outline-none focus:border-jarvis-accent focus:ring-1 focus:ring-jarvis-accent/30"
        />
      </div>

      {/* Filters */}
      <div className="flex gap-2 mb-4">
        {(['all', 'success', 'failure'] as const).map((filter) => (
          <button
            key={filter}
            onClick={() => setSelectedFilter(filter)}
            className={`
              px-3 py-1.5 rounded-lg text-xs font-medium transition-all
              ${selectedFilter === filter
                ? 'bg-jarvis-accent/10 text-jarvis-accent border border-jarvis-accent/30'
                : 'text-jarvis-dim hover:text-jarvis-text border border-transparent'
              }
            `}
          >
            {filter.charAt(0).toUpperCase() + filter.slice(1)}
          </button>
        ))}
      </div>

      {/* Memory List */}
      <div className="space-y-3">
        {memories.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-jarvis-dim">No memories stored yet.</p>
            <p className="text-xs text-jarvis-dim mt-1">
              Memories are created when tasks are executed.
            </p>
          </div>
        ) : (
          memories.map((memory, i) => (
            <div
              key={i}
              className="glass-panel p-4 hover:border-jarvis-accent/20 transition-all cursor-pointer"
            >
              <div className="flex items-start justify-between mb-2">
                <div className="flex items-center gap-2">
                  {memory.score > 80 ? (
                    <CheckCircle className="w-4 h-4 text-jarvis-success" />
                  ) : memory.score < 40 ? (
                    <AlertTriangle className="w-4 h-4 text-jarvis-danger" />
                  ) : (
                    <Clock className="w-4 h-4 text-jarvis-warning" />
                  )}
                  <span className="text-sm font-medium line-clamp-1">
                    {memory.task}
                  </span>
                </div>
                <span className={`
                  text-xs font-mono px-2 py-0.5 rounded-full
                  ${memory.score > 80 ? 'bg-jarvis-success/10 text-jarvis-success' : ''}
                  ${memory.score >= 40 && memory.score <= 80 ? 'bg-jarvis-warning/10 text-jarvis-warning' : ''}
                  ${memory.score < 40 ? 'bg-jarvis-danger/10 text-jarvis-danger' : ''}
                `}>
                  {memory.score.toFixed(0)}
                </span>
              </div>
              <p className="text-xs text-jarvis-dim line-clamp-2">
                {memory.result}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  )
}

function StatCard({
  icon: Icon, label, value, color,
}: {
  icon: React.ComponentType<{ className?: string }>
  label: string
  value: string
  color: string
}) {
  return (
    <div className="glass-panel p-4">
      <div className="flex items-center gap-2 mb-2">
        <Icon className={`w-4 h-4 ${color}`} />
        <span className="text-xs text-jarvis-dim">{label}</span>
      </div>
      <span className={`text-2xl font-bold font-mono ${color}`}>
        {value}
      </span>
    </div>
  )
}
