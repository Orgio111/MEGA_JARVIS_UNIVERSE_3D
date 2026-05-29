import { useEffect, useState, useRef } from 'react'
import { useSwarmStore } from './state/useSwarmStore'
import { useSwarmSocket } from './hooks/useSwarmSocket'
import { Universe3D } from './components/Universe3D'
import { GodPanel } from './components/GodPanel'
import { SwarmStream } from './components/SwarmStream'
import { MemoryDashboard } from './components/MemoryDashboard'
import { LivingWorld } from './components/LivingWorld'
import { TopBar } from './components/TopBar'

export function App() {
  const { connect, disconnect } = useSwarmSocket()
  const { isConnected } = useSwarmStore()
  const [activePanel, setActivePanel] = useState<'universe' | 'world' | 'agents' | 'memory' | 'logs'>('universe')

  useEffect(() => {
    connect()
    return () => disconnect()
  }, [])

  return (
    <div className="h-screen w-screen flex flex-col bg-jarvis-bg text-jarvis-text overflow-hidden">
      {/* Top Navigation */}
      <TopBar activePanel={activePanel} onPanelChange={setActivePanel} />

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel - God Controls */}
        <div className="w-72 flex-shrink-0 border-r border-jarvis-border">
          <GodPanel />
        </div>

        {/* Center - Main View */}
        <div className="flex-1 relative overflow-hidden">
          {activePanel === 'universe' && <Universe3D />}
          {activePanel === 'world' && <LivingWorld />}
          {activePanel === 'agents' && <SwarmStream />}
          {activePanel === 'memory' && <MemoryDashboard />}
          {activePanel === 'logs' && (
            <div className="p-6 h-full overflow-auto">
              <LiveLogs />
            </div>
          )}
        </div>

        {/* Right Panel - Agent Activity */}
        <div className="w-80 flex-shrink-0 border-l border-jarvis-border overflow-hidden">
          <SwarmStream compact />
        </div>
      </div>

      {/* Connection Status */}
      <div className="fixed bottom-4 left-4 flex items-center gap-2 text-xs font-mono">
        <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-jarvis-success' : 'bg-jarvis-danger'}`} />
        <span className="text-jarvis-dim">
          {isConnected ? 'Swarm Connected' : 'Disconnected'}
        </span>
      </div>
    </div>
  )
}

function LiveLogs() {
  const { logs } = useSwarmStore()
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new logs
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [logs.length])

  const toggleExpand = (i: number) => {
    setExpandedIndex(expandedIndex === i ? null : i)
  }

  return (
    <div ref={scrollRef} className="h-full overflow-auto">
      <div className="font-mono text-xs space-y-0.5">
        <h2 className="text-lg font-sans font-semibold text-jarvis-accent mb-4">
          System Logs
        </h2>
        {logs.length === 0 ? (
          <p className="text-jarvis-dim">Waiting for system events...</p>
        ) : (
          logs.map((log, i) => (
            <div key={i}>
              {/* Log line — clickable if it has a response */}
              <button
                onClick={() => log.response ? toggleExpand(i) : null}
                className={`
                  w-full text-left flex gap-2 py-0.5 px-1 rounded transition-colors
                  ${log.response ? 'hover:bg-jarvis-surface cursor-pointer' : 'cursor-default'}
                  ${expandedIndex === i ? 'bg-jarvis-surface/50' : ''}
                `}
              >
                <span className="text-jarvis-dim shrink-0">{log.timestamp}</span>
                <span className={`shrink-0
                  ${log.level === 'error' ? 'text-jarvis-danger' : ''}
                  ${log.level === 'warn' ? 'text-jarvis-warning' : ''}
                  ${log.level === 'info' ? 'text-jarvis-accent' : ''}
                  ${log.level === 'success' ? 'text-jarvis-success' : ''}
                `}>
                  [{log.level.toUpperCase()}]
                </span>
                <span className="text-jarvis-text whitespace-pre-wrap text-left flex-1 min-w-0">
                  {log.message}
                </span>
                {log.response && (
                  <span className="shrink-0 text-jarvis-dim mt-0.5">
                    {expandedIndex === i ? '▲' : '▼'}
                  </span>
                )}
              </button>

              {/* Expanded response panel */}
              {expandedIndex === i && log.response && (
                <div className="ml-8 mr-2 mb-2 p-3 rounded-lg border border-jarvis-accent/20 bg-jarvis-accent/5">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-jarvis-accent">
                      AI Response
                    </div>
                    {log.score !== undefined && (
                      <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded
                        ${log.score >= 70 ? 'bg-jarvis-success/10 text-jarvis-success' : ''}
                        ${log.score >= 40 && log.score < 70 ? 'bg-jarvis-warning/10 text-jarvis-warning' : ''}
                        ${log.score < 40 ? 'bg-jarvis-danger/10 text-jarvis-danger' : ''}
                      `}>
                        Score: {log.score}
                      </span>
                    )}
                  </div>
                  <div className="text-xs leading-relaxed whitespace-pre-wrap text-jarvis-text">
                    {log.response}
                  </div>
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  )
}
