import { useEffect, useState } from 'react'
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

  return (
    <div className="font-mono text-xs space-y-1">
      <h2 className="text-lg font-sans font-semibold text-jarvis-accent mb-4">
        System Logs
      </h2>
      {logs.length === 0 ? (
        <p className="text-jarvis-dim">Waiting for system events...</p>
      ) : (
        logs.map((log, i) => (
          <div key={i} className="flex gap-2">
            <span className="text-jarvis-dim">{log.timestamp}</span>
            <span className={`
              ${log.level === 'error' ? 'text-jarvis-danger' : ''}
              ${log.level === 'warn' ? 'text-jarvis-warning' : ''}
              ${log.level === 'info' ? 'text-jarvis-accent' : ''}
              ${log.level === 'success' ? 'text-jarvis-success' : ''}
            `}>
              [{log.level.toUpperCase()}]
            </span>
            <span className="text-jarvis-text">{log.message}</span>
          </div>
        ))
      )}
    </div>
  )
}
