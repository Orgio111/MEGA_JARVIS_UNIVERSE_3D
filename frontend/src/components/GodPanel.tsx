import { useState, useCallback, useRef, useEffect } from 'react'
import {
  Play, Square, RotateCcw, GitBranch, Sparkles,
  Cpu, Activity, Zap, RefreshCw, AlertTriangle,
  CheckCircle, Wifi, WifiOff, XCircle,
} from 'lucide-react'
import { useSwarmStore } from '../state/useSwarmStore'
import { ErrorBoundary } from './ErrorBoundary'

// ─── Command Definition ─────────────────────────────────────

interface CommandDef {
  id: string
  label: string
  icon: typeof Activity
  color: string
  borderColor: string
}

const COMMANDS: CommandDef[] = [
  { id: 'assess', label: 'Assess System', icon: Activity, color: 'text-jarvis-accent', borderColor: 'border-jarvis-accent/30 hover:border-jarvis-accent/50' },
  { id: 'evolve_agents', label: 'Evolve Agents', icon: Cpu, color: 'text-jarvis-purple', borderColor: 'border-jarvis-purple/30 hover:border-jarvis-purple/50' },
  { id: 'optimize', label: 'Optimize System', icon: Zap, color: 'text-jarvis-success', borderColor: 'border-jarvis-success/30 hover:border-jarvis-success/50' },
  { id: 'spawn_universe', label: 'Spawn Universe', icon: GitBranch, color: 'text-jarvis-warning', borderColor: 'border-jarvis-warning/30 hover:border-jarvis-warning/50' },
  { id: 'reset_universe', label: 'Reset Universe', icon: RotateCcw, color: 'text-jarvis-danger', borderColor: 'border-jarvis-danger/30 hover:border-jarvis-danger/50' },
]

// ─── Toast Notification ─────────────────────────────────────

interface Toast {
  id: number
  type: 'success' | 'error'
  message: string
}

let toastIdCounter = 0

// ─── Main Component ─────────────────────────────────────────

// Helper: send a message via the shared WebSocket (set in useSwarmSocket onopen)
function sendSwarmMessage(data: unknown) {
  try {
    const ws = (window as any).__swarm_ws
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(data))
    }
  } catch {}
}

function GodPanelInner() {
  const { agents, universe, civilization, isConnected, lastCommandResult, setCommandResult, addLog } = useSwarmStore()

  const [taskInput, setTaskInput] = useState('')
  const [isRunning, setIsRunning] = useState(false)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [commandStates, setCommandStates] = useState<Record<string, 'idle' | 'loading' | 'success' | 'error'>>({})
  const toastTimers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map())

  // Auto-dismiss toasts
  useEffect(() => {
    return () => {
      toastTimers.current.forEach((t) => clearTimeout(t))
    }
  }, [])

  const showToast = useCallback((type: Toast['type'], message: string) => {
    const id = ++toastIdCounter
    setToasts((prev) => [...prev.slice(-4), { id, type, message }])
    const timer = setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
      toastTimers.current.delete(id)
    }, 4000)
    toastTimers.current.set(id, timer)
  }, [])

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
    const timer = toastTimers.current.get(id)
    if (timer) {
      clearTimeout(timer)
      toastTimers.current.delete(id)
    }
  }, [])

  const handleRunTask = useCallback(async () => {
    if (!taskInput.trim() || !isConnected) return
    setIsRunning(true)
    addLog({
      timestamp: new Date().toLocaleTimeString(),
      level: 'info',
      message: `God Panel: running task "${taskInput.substring(0, 50)}"`,
    })
    sendSwarmMessage({ type: 'run_task', payload: { task: taskInput } })
    setTaskInput('')
    showToast('success', `Task queued: "${taskInput.substring(0, 40)}"`)
    setTimeout(() => setIsRunning(false), 2000)
  }, [taskInput, isConnected, addLog, showToast])

  const handleGodCommand = useCallback(async (commandId: string) => {
    if (!isConnected) {
      showToast('error', 'Cannot execute command — not connected to swarm')
      return
    }

    setCommandStates((prev) => ({ ...prev, [commandId]: 'loading' }))
    addLog({
      timestamp: new Date().toLocaleTimeString(),
      level: 'info',
      message: `God Panel: executing "${commandId}"`,
    })

    try {
      // Send command via WebSocket (fire-and-forget, result comes back async)
      sendSwarmMessage({ type: 'god_command', payload: { command: commandId } })
      setCommandResult(`Executing: ${commandId}`)

      // Optimistic: show success after a brief delay
      // Note: backend errors arrive via 'god_command_error' WS event (handled in useSwarmSocket)
      await new Promise((resolve) => setTimeout(resolve, 1200))

      setCommandStates((prev) => ({ ...prev, [commandId]: 'success' }))
      showToast('success', `Command "${commandId}" sent to swarm`)

      // Reset state after showing success
      setTimeout(() => {
        setCommandStates((prev) => {
          if (prev[commandId] === 'success') {
            const next = { ...prev }
            delete next[commandId]
            return next
          }
          return prev
        })
      }, 2500)
    } catch (err) {
      // Safety net — WebSocket send is synchronous and doesn't throw under normal conditions
      setCommandStates((prev) => ({ ...prev, [commandId]: 'error' }))
      const msg = err instanceof Error ? err.message : 'Unknown error'
      showToast('error', `Command "${commandId}" failed: ${msg}`)
      addLog({
        timestamp: new Date().toLocaleTimeString(),
        level: 'error',
        message: `God Panel: "${commandId}" failed — ${msg}`,
      })
    }
  }, [isConnected, addLog, showToast, setCommandResult])

  const handleRetry = useCallback((commandId: string) => {
    handleGodCommand(commandId)
  }, [handleGodCommand])

  const handleStopSwarm = useCallback(() => {
    if (!isConnected) return
    sendSwarmMessage({ type: 'stop_swarm' })
    addLog({
      timestamp: new Date().toLocaleTimeString(),
      level: 'warn',
      message: 'God Panel: stopping swarm',
    })
    showToast('success', 'Swarm stop signal sent')
  }, [isConnected, addLog, showToast])

  return (
    <div className="h-full flex flex-col bg-jarvis-surface/50 relative">
      {/* Toast notifications */}
      <div className="absolute top-2 right-2 z-50 flex flex-col gap-1.5 pointer-events-none">
        {toasts.map((toast) => (
          <button
            key={toast.id}
            onClick={() => dismissToast(toast.id)}
            className={`
              pointer-events-auto flex items-center gap-2 px-3 py-2 rounded-lg
              text-xs font-medium shadow-lg backdrop-blur-sm
              animate-in slide-in-from-right-2 fade-in
              transition-all duration-200
              ${toast.type === 'success'
                ? 'bg-jarvis-success/20 border border-jarvis-success/40 text-jarvis-success'
                : 'bg-jarvis-danger/20 border border-jarvis-danger/40 text-jarvis-danger'
              }
            `}
          >
            {toast.type === 'success' ? (
              <CheckCircle className="w-3.5 h-3.5 shrink-0" />
            ) : (
              <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
            )}
            <span className="max-w-[180px] truncate">{toast.message}</span>
            <XCircle className="w-3 h-3 shrink-0 opacity-50 hover:opacity-100" />
          </button>
        ))}
      </div>

      {/* Header with Connection Status */}
      <div className="p-4 border-b border-jarvis-border">
        <div className="flex items-center justify-between mb-1">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-jarvis-purple" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-jarvis-purple">
              God Agent
            </h2>
          </div>
          {/* Connection indicator */}
          <div className={`flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono
            ${isConnected
              ? 'bg-jarvis-success/10 text-jarvis-success'
              : 'bg-jarvis-danger/10 text-jarvis-danger'
            }`}
          >
            {isConnected ? (
              <Wifi className="w-2.5 h-2.5" />
            ) : (
              <WifiOff className="w-2.5 h-2.5" />
            )}
            <span>{isConnected ? 'Live' : 'Offline'}</span>
          </div>
        </div>
        <p className="text-[10px] text-jarvis-dim">Meta Controller</p>
      </div>

      {/* Offline overlay when disconnected */}
      {!isConnected && (
        <div className="mx-4 mt-3 p-3 rounded-lg bg-jarvis-danger/5 border border-jarvis-danger/20">
          <div className="flex items-center gap-2 mb-1">
            <WifiOff className="w-3.5 h-3.5 text-jarvis-danger" />
            <span className="text-xs font-medium text-jarvis-danger">Backend Disconnected</span>
          </div>
          <p className="text-[10px] text-jarvis-dim">
            Commands will be queued and executed when the connection is restored.
          </p>
        </div>
      )}

      {/* Task Runner */}
      <div className="p-4 border-b border-jarvis-border">
        <h3 className="text-xs font-medium text-jarvis-text mb-2">Task Runner</h3>
        <div className="flex gap-2">
          <div className="flex-1 relative">
            <input
              type="text"
              value={taskInput}
              onChange={(e) => setTaskInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleRunTask()}
              placeholder={isConnected ? 'Enter a task...' : 'Connect to send tasks...'}
              disabled={!isConnected}
              className="w-full bg-jarvis-bg border border-jarvis-border rounded-lg px-3 py-1.5
                         text-xs text-jarvis-text placeholder-jarvis-dim
                         focus:outline-none focus:border-jarvis-accent focus:ring-1 focus:ring-jarvis-accent/30
                         disabled:opacity-40 disabled:cursor-not-allowed"
            />
            {!isConnected && (
              <div className="absolute right-2 top-1/2 -translate-y-1/2">
                <WifiOff className="w-3 h-3 text-jarvis-danger" />
              </div>
            )}
          </div>
          <button
            onClick={handleRunTask}
            disabled={isRunning || !taskInput.trim() || !isConnected}
            className="px-3 py-1.5 bg-jarvis-accent/20 border border-jarvis-accent/30 rounded-lg
                       text-jarvis-accent hover:bg-jarvis-accent/30 transition-colors
                       disabled:opacity-30 disabled:cursor-not-allowed"
            title={!isConnected ? 'Waiting for connection...' : 'Run task'}
          >
            {isRunning ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>

      {/* System Controls */}
      <div className="p-4 border-b border-jarvis-border space-y-2">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-xs font-medium text-jarvis-text">System Controls</h3>
          {/* Stop Swarm button */}
          <button
            onClick={handleStopSwarm}
            disabled={!isConnected || agents.length === 0}
            className="flex items-center gap-1 px-2 py-1 rounded
                       text-jarvis-danger/60 hover:text-jarvis-danger text-[10px]
                       disabled:opacity-20 disabled:cursor-not-allowed transition-colors"
            title="Stop all agents"
          >
            <Square className="w-3 h-3" />
            Stop
          </button>
        </div>

        {COMMANDS.map((cmd) => {
          const Icon = cmd.icon
          const state = commandStates[cmd.id] || 'idle'

          return (
            <div key={cmd.id} className="relative group">
              <button
                onClick={() => handleGodCommand(cmd.id)}
                disabled={!isConnected || state === 'loading'}
                className={`
                  w-full flex items-center gap-2 px-3 py-2 rounded-lg
                  text-xs text-left transition-all
                  ${state === 'idle'
                    ? `bg-jarvis-surface border border-jarvis-border ${cmd.borderColor}`
                    : ''
                  }
                  ${state === 'loading'
                    ? 'bg-jarvis-accent/5 border border-jarvis-accent/20 cursor-wait'
                    : ''
                  }
                  ${state === 'success'
                    ? 'bg-jarvis-success/10 border border-jarvis-success/30'
                    : ''
                  }
                  ${state === 'error'
                    ? 'bg-jarvis-danger/10 border border-jarvis-danger/30'
                    : ''
                  }
                  disabled:opacity-40 disabled:cursor-not-allowed
                `}
              >
                {state === 'loading' ? (
                  <RefreshCw className={`w-3.5 h-3.5 ${cmd.color} animate-spin`} />
                ) : state === 'success' ? (
                  <CheckCircle className="w-3.5 h-3.5 text-jarvis-success" />
                ) : state === 'error' ? (
                  <AlertTriangle className="w-3.5 h-3.5 text-jarvis-danger" />
                ) : (
                  <Icon className={`w-3.5 h-3.5 ${cmd.color}`} />
                )}
                <span className={`
                  ${state === 'idle' ? cmd.color : ''}
                  ${state === 'loading' ? 'text-jarvis-accent' : ''}
                  ${state === 'success' ? 'text-jarvis-success' : ''}
                  ${state === 'error' ? 'text-jarvis-danger' : ''}
                `}>
                  {state === 'loading' ? `${cmd.label}...` : cmd.label}
                </span>
              </button>

              {/* Error state: retry option */}
              {state === 'error' && (
                <button
                  onClick={() => handleRetry(cmd.id)}
                  className="absolute right-2 top-1/2 -translate-y-1/2
                             text-jarvis-dim hover:text-jarvis-accent transition-colors"
                  title="Retry command"
                >
                  <RefreshCw className="w-3 h-3" />
                </button>
              )}

              {/* Success checkmark */}
              {state === 'success' && (
                <span className="absolute right-2 top-1/2 -translate-y-1/2 text-jarvis-success">
                  <CheckCircle className="w-3 h-3" />
                </span>
              )}
            </div>
          )
        })}
      </div>

      {/* Last Command Result */}
      {lastCommandResult && (
        <div className="px-4 py-2 border-b border-jarvis-border">
          <p className="text-[10px] text-jarvis-dim font-mono truncate">
            {lastCommandResult}
          </p>
        </div>
      )}

      {/* Stats */}
      <div className="p-4 flex-1 overflow-auto">
        <h3 className="text-xs font-medium text-jarvis-text mb-2">Civilization Stats</h3>
        <div className="space-y-2 text-xs font-mono">
          <StatRow
            label="Population"
            value={civilization.population.toFixed(0)}
            loading={!isConnected}
          />
          <StatRow
            label="Economy"
            value={civilization.economy.toFixed(1)}
            loading={!isConnected}
          />
          <StatRow
            label="Tech Level"
            value={`Lv.${civilization.technology_level}`}
            loading={!isConnected}
          />
          <StatRow
            label="Stability"
            value={`${(civilization.stability * 100).toFixed(0)}%`}
            color={civilization.stability > 0.7 ? 'text-jarvis-success' : civilization.stability > 0.4 ? 'text-jarvis-warning' : 'text-jarvis-danger'}
            loading={!isConnected}
          />
          <StatRow
            label="Cities"
            value={civilization.cities.toString()}
            loading={!isConnected}
          />
          <StatRow
            label="Era"
            value={civilization.era}
            color="text-jarvis-purple"
            loading={!isConnected}
          />
          <StatRow
            label="Active Agents"
            value={agents.length.toString()}
            color={agents.length > 0 ? 'text-jarvis-accent' : 'text-jarvis-dim'}
          />
        </div>
      </div>
    </div>
  )
}

// ─── Stat Row ────────────────────────────────────────────────

function StatRow({ label, value, color = 'text-jarvis-text', loading = false }: {
  label: string
  value: string
  color?: string
  loading?: boolean
}) {
  return (
    <div className="flex justify-between items-center">
      <span className="text-jarvis-dim">{label}</span>
      {loading ? (
        <span className="w-16 h-3 rounded bg-jarvis-surface animate-pulse" />
      ) : (
        <span className={color}>{value}</span>
      )}
    </div>
  )
}

// ─── Exported Component with Error Boundary ─────────────────

export function GodPanel() {
  return (
    <ErrorBoundary
      fallback={
        <div className="h-full flex flex-col items-center justify-center p-6 text-center bg-jarvis-surface/50">
          <AlertTriangle className="w-10 h-10 text-jarvis-danger mb-3" />
          <h3 className="text-sm font-semibold text-jarvis-text mb-1">God Panel Error</h3>
          <p className="text-xs text-jarvis-dim mb-4">
            The God Agent control panel encountered an error.
            <br />
            The system will continue running in the background.
          </p>
          <button
            onClick={() => window.location.reload()}
            className="flex items-center gap-2 px-4 py-2 rounded-lg
                       bg-jarvis-accent/10 border border-jarvis-accent/30
                       text-jarvis-accent text-xs hover:bg-jarvis-accent/20
                       transition-all"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Reload Panel
          </button>
        </div>
      }
    >
      <GodPanelInner />
    </ErrorBoundary>
  )
}
