import { useCallback, useRef } from 'react'
import { useSwarmStore } from '../state/useSwarmStore'

const MAX_RECONNECT_DELAY = 30_000 // 30 seconds
const INITIAL_RECONNECT_DELAY = 1_000 // 1 second
const BACKOFF_MULTIPLIER = 1.5

export function useSwarmSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectAttemptRef = useRef(0)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const mountedRef = useRef(true)

  // Use refs for mutual function references to avoid temporal dead zone issues
  const connectRef = useRef<() => void>(() => {})
  const scheduleReconnectRef = useRef<() => void>(() => {})

  const {
    setConnected,
    updateAgent,
    addLog,
    updateUniverse,
    updateCivilization,
    setMemories,
    setCommandResult,
  } = useSwarmStore()

  const scheduleReconnect = useCallback(() => {
    if (!mountedRef.current) return

    const attempt = reconnectAttemptRef.current
    const delay = Math.min(
      INITIAL_RECONNECT_DELAY * Math.pow(BACKOFF_MULTIPLIER, attempt),
      MAX_RECONNECT_DELAY
    )

    // Add jitter: ±25%
    const jitter = delay * (0.75 + Math.random() * 0.5)

    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current)
    }

    reconnectTimerRef.current = setTimeout(() => {
      if (mountedRef.current) {
        reconnectAttemptRef.current += 1
        addLog({
          timestamp: new Date().toLocaleTimeString(),
          level: 'info',
          message: `Reconnecting... (attempt ${reconnectAttemptRef.current}, delay ${Math.round(jitter)}ms)`,
        })
        connectRef.current()
      }
    }, jitter)
  }, [])

  scheduleReconnectRef.current = scheduleReconnect

  const connect = useCallback(() => {
    if (!mountedRef.current) return
    if (wsRef.current?.readyState === WebSocket.OPEN) return
    if (wsRef.current?.readyState === WebSocket.CONNECTING) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws`

    try {
      const ws = new WebSocket(wsUrl)

      ws.onopen = () => {
        reconnectAttemptRef.current = 0
        setConnected(true)
        addLog({
          timestamp: new Date().toLocaleTimeString(),
          level: 'success',
          message: 'Connected to Jarvis Swarm',
        })

        // Expose WebSocket for store actions (LivingWorld controls, etc.)
        ;(window as any).__swarm_ws = ws

        // Subscribe to events
        ws.send(JSON.stringify({ type: 'subscribe', channels: ['agents', 'universe', 'memory'] }))
      }

      ws.onclose = () => {
        setConnected(false)
        addLog({
          timestamp: new Date().toLocaleTimeString(),
          level: 'warn',
          message: 'WebSocket disconnected',
        })
        scheduleReconnectRef.current()
      }

      ws.onerror = () => {
        // onclose will fire after onerror, so reconnection is handled there
        addLog({
          timestamp: new Date().toLocaleTimeString(),
          level: 'error',
          message: 'WebSocket connection error',
        })
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)

          // Handle both { type, data } and { type, agent_id, status } formats
          switch (msg.type) {
            case 'agent_update': {
              const data = msg.data || msg
              updateAgent(data)
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'info',
                message: `Agent ${data.agent_id}: ${data.status}`,
              })
              break
            }

            case 'universe_update':
              updateUniverse(msg.data)
              break

            case 'memory_event':
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'info',
                message: `Memory: ${msg.data?.task?.substring(0, 50) || 'updated'}`,
              })
              break

            case 'task_start':
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'info',
                message: `Task started: ${msg.data?.task?.substring(0, 50) || ''}`,
              })
              break

            case 'task_complete':
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'success',
                message: `Task completed: ${msg.data?.task?.substring(0, 50) || ''}`,
              })
              break

            case 'task_error':
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'error',
                message: `Task error: ${msg.data?.error?.substring(0, 100) || ''}`,
              })
              break

            case 'god_command_result':
              setCommandResult(msg.data)
              break

            case 'god_command_error':
              addLog({
                timestamp: new Date().toLocaleTimeString(),
                level: 'error',
                message: `God command error: ${msg.data?.error?.substring(0, 100) || ''}`,
              })
              break

            case 'swarm_update':
              if (msg.data?.agents) {
                msg.data.agents.forEach((agent: Record<string, unknown>) => {
                  updateAgent(agent as any)
                })
              }
              break
          }
        } catch (e) {
          // Ignore parse errors
        }
      }

      wsRef.current = ws
    } catch (e) {
      addLog({
        timestamp: new Date().toLocaleTimeString(),
        level: 'error',
        message: 'Failed to create WebSocket connection',
      })
      scheduleReconnectRef.current()
    }
  }, [])

  connectRef.current = connect

  const disconnect = useCallback(() => {
    mountedRef.current = false
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current)
      reconnectTimerRef.current = null
    }
    if (wsRef.current) {
      wsRef.current.close()
      wsRef.current = null
    }
  }, [])

  const send = useCallback((data: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
    }
  }, [])

  return { connect, disconnect, send }
}
