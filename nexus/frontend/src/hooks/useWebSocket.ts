/**
 * NEXUS — WebSocket Hook
 * Auto-connects to the NEXUS WebSocket, handles reconnection, and routes events to Zustand.
 */
import { useEffect, useRef } from 'react'
import { createWorkflowSocket } from '../lib/api'
import { useNexusStore } from '../store/nexus.store'

export function useWebSocket(workflowId?: string) {
  const wsRef = useRef<WebSocket | null>(null)
  const retryRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const setConnected = useNexusStore((s) => s.setWsConnected)
  const handleEvent = useNexusStore((s) => s.handleWsEvent)

  useEffect(() => {
    let destroyed = false

    function connect() {
      if (destroyed) return
      const ws = createWorkflowSocket(workflowId)
      wsRef.current = ws

      ws.onopen = () => {
        setConnected(true)
        // Clear retry backoff on successful connection
        if (retryRef.current) clearTimeout(retryRef.current)
      }

      ws.onmessage = (e) => {
        try {
          const event = JSON.parse(e.data)
          handleEvent(event)
        } catch (_) {
          // non-JSON message (ping/pong), ignore
        }
      }

      ws.onerror = () => setConnected(false)

      ws.onclose = () => {
        setConnected(false)
        if (!destroyed) {
          // Exponential backoff reconnect
          retryRef.current = setTimeout(connect, 3000)
        }
      }
    }

    connect()

    return () => {
      destroyed = true
      if (retryRef.current) clearTimeout(retryRef.current)
      wsRef.current?.close()
    }
  }, [workflowId])

  return wsRef
}
