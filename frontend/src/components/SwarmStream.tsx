import { useSwarmStore, type Agent } from '../state/useSwarmStore'
import { motion, AnimatePresence } from 'framer-motion'

const roleColors: Record<string, string> = {
  coder: 'border-jarvis-accent text-jarvis-accent',
  browser: 'border-jarvis-success text-jarvis-success',
  system: 'border-jarvis-danger text-jarvis-danger',
  research: 'border-jarvis-purple text-jarvis-purple',
  coordinator: 'border-jarvis-warning text-jarvis-warning',
  general: 'border-jarvis-dim text-jarvis-dim',
}

const emotionEmojis: Record<string, string> = {
  joy: '✨',
  fear: '⚠️',
  focus: '🎯',
  curiosity: '🔮',
  calm: '🌊',
}

export function SwarmStream({ compact = false }: { compact?: boolean }) {
  const { agents, addLog, logs } = useSwarmStore()

  const handleStop = (agentId: string) => {
    addLog({
      timestamp: new Date().toLocaleTimeString(),
      level: 'warn',
      message: `Agent ${agentId} stopped`,
    })
  }

  if (compact) {
    return (
      <div className="h-full flex flex-col">
        <div className="p-3 border-b border-jarvis-border">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-jarvis-accent">
            Active Agents
          </h2>
        </div>

        <div className="flex-1 overflow-auto p-3 space-y-2">
          <AnimatePresence>
            {agents.length === 0 ? (
              <p className="text-xs text-jarvis-dim text-center py-8">
                No active agents
              </p>
            ) : (
              agents.map((agent) => (
                <motion.div
                  key={agent.id}
                  initial={{ opacity: 0, x: 20 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -20 }}
                  className={`
                    p-2 rounded-lg border bg-jarvis-surface/50 text-xs
                    ${roleColors[agent.role] || 'border-jarvis-dim text-jarvis-dim'}
                  `}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-mono text-[10px] opacity-70">{agent.id}</span>
                    <AgentStatus status={agent.status} />
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] uppercase tracking-wider opacity-70">
                      {agent.role}
                    </span>
                    <span className="text-[10px]">
                      {emotionEmojis[agent.emotion] || ''}
                    </span>
                    <span className="text-[10px] ml-auto">
                      Score: {agent.score.toFixed(0)}
                    </span>
                  </div>
                  {agent.current_task && (
                    <div className="mt-1 text-[10px] text-jarvis-dim truncate">
                      {agent.current_task.substring(0, 60)}
                    </div>
                  )}
                </motion.div>
              ))
            )}
          </AnimatePresence>
        </div>
      </div>
    )
  }

  // Full view
  return (
    <div className="p-6 h-full overflow-auto">
      <h2 className="text-lg font-semibold text-jarvis-accent mb-4">Agent Swarm</h2>

      <div className="grid grid-cols-2 gap-4">
        {agents.map((agent) => (
          <AgentCard
            key={agent.id}
            agent={agent}
            onStop={() => handleStop(agent.id)}
          />
        ))}
      </div>

      {agents.length === 0 && (
        <div className="text-center py-12">
          <p className="text-jarvis-dim">No agents spawned yet.</p>
          <p className="text-xs text-jarvis-dim mt-1">
            Run a task or use God Agent to spawn agents.
          </p>
        </div>
      )}

      {/* Recent logs */}
      <div className="mt-8">
        <h3 className="text-sm font-medium text-jarvis-text mb-3">Recent Activity</h3>
        <div className="space-y-1 font-mono text-xs">
          {logs.slice(-10).reverse().map((log, i) => (
            <div key={i} className="flex gap-2">
              <span className="text-jarvis-dim shrink-0">{log.timestamp}</span>
              <span className={`
                ${log.level === 'error' ? 'text-jarvis-danger' : ''}
                ${log.level === 'warn' ? 'text-jarvis-warning' : ''}
                ${log.level === 'info' ? 'text-jarvis-accent' : ''}
                ${log.level === 'success' ? 'text-jarvis-success' : ''}
              `}>
                [{log.level.toUpperCase()}]
              </span>
              <span className="truncate">{log.message}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function AgentCard({ agent, onStop }: { agent: Agent; onStop: () => void }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className={`
        glass-panel p-4 border-l-4
        ${roleColors[agent.role]?.split(' ')[0] || 'border-jarvis-dim'}
      `}
    >
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-mono text-jarvis-dim">{agent.id}</span>
          <AgentStatus status={agent.status} />
        </div>
        <button
          onClick={onStop}
          className="text-jarvis-dim hover:text-jarvis-danger transition-colors"
        >
          ✕
        </button>
      </div>

      <div className="space-y-1 text-xs">
        <div className="flex justify-between">
          <span className="text-jarvis-dim">Role</span>
          <span className="capitalize font-medium">{agent.role}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-jarvis-dim">Emotion</span>
          <span className="capitalize">{agent.emotion}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-jarvis-dim">Energy</span>
          <div className="flex items-center gap-1">
            <div className="w-16 h-1.5 bg-jarvis-bg rounded-full overflow-hidden">
              <div
                className="h-full bg-jarvis-accent rounded-full transition-all"
                style={{ width: `${agent.energy * 100}%` }}
              />
            </div>
            <span>{(agent.energy * 100).toFixed(0)}%</span>
          </div>
        </div>
        <div className="flex justify-between">
          <span className="text-jarvis-dim">Score</span>
          <span className={`font-mono ${agent.score > 70 ? 'text-jarvis-success' : agent.score > 40 ? 'text-jarvis-warning' : 'text-jarvis-danger'}`}>
            {agent.score.toFixed(1)}
          </span>
        </div>
        {agent.current_task && (
          <div className="mt-2 pt-2 border-t border-jarvis-border">
            <span className="text-jarvis-dim">Task:</span>
            <p className="text-jarvis-text mt-1">{agent.current_task.substring(0, 100)}</p>
          </div>
        )}
      </div>
    </motion.div>
  )
}

function AgentStatus({ status }: { status: string }) {
  return (
    <span className={`status-dot status-dot--${status}`} title={status} />
  )
}
