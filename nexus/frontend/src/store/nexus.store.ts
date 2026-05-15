/**
 * NEXUS — Zustand Global State Store
 * Manages live workflow state, WebSocket connection, and UI preferences.
 */
import { create } from 'zustand'
import { devtools, subscribeWithSelector } from 'zustand/middleware'

export type WorkflowStatus = 'pending' | 'running' | 'waiting_approval' | 'completed' | 'failed' | 'recovered' | 'cancelled'
export type Severity = 'P1' | 'P2' | 'P3' | 'P4'

export interface Workflow {
  id: string
  title: string
  source: string
  status: WorkflowStatus
  severity?: Severity
  confidence?: number
  rca_summary?: string
  action_taken?: string
  created_at: string
  updated_at: string
  started_at?: string
  completed_at?: string
  retry_count: number
}

export interface AgentStatus {
  name: string
  status: 'idle' | 'running' | 'completed' | 'failed'
  duration_ms?: number
  tool_calls?: number
}

export interface LogEntry {
  ts: string
  message: string
  level: 'info' | 'warn' | 'error' | 'success'
  workflow_id?: string
}

export interface WSEvent {
  type: string
  workflow_id?: string
  [key: string]: unknown
}

interface NexusStore {
  // Workflows
  workflows: Record<string, Workflow>
  activeWorkflowId: string | null
  setActiveWorkflow: (id: string | null) => void
  upsertWorkflow: (w: Partial<Workflow> & { id: string }) => void

  // Agents
  agentStatuses: Record<string, AgentStatus>
  setAgentStatus: (workflowId: string, agent: AgentStatus) => void

  // Live logs
  logs: LogEntry[]
  addLog: (entry: LogEntry) => void
  clearLogs: () => void

  // WebSocket
  wsConnected: boolean
  setWsConnected: (v: boolean) => void
  handleWsEvent: (event: WSEvent) => void

  // UI
  sidebarOpen: boolean
  setSidebarOpen: (v: boolean) => void
}

export const useNexusStore = create<NexusStore>()(
  devtools(
    subscribeWithSelector((set, get) => ({
      workflows: {},
      activeWorkflowId: null,
      setActiveWorkflow: (id) => set({ activeWorkflowId: id }),
      upsertWorkflow: (w) =>
        set((s) => ({
          workflows: { ...s.workflows, [w.id]: { ...s.workflows[w.id], ...w } as Workflow },
        })),

      agentStatuses: {},
      setAgentStatus: (workflowId, agent) =>
        set((s) => ({
          agentStatuses: { ...s.agentStatuses, [`${workflowId}:${agent.name}`]: agent },
        })),

      logs: [],
      addLog: (entry) =>
        set((s) => ({
          logs: [entry, ...s.logs].slice(0, 500), // keep last 500
        })),
      clearLogs: () => set({ logs: [] }),

      wsConnected: false,
      setWsConnected: (v) => set({ wsConnected: v }),
      handleWsEvent: (event) => {
        const { upsertWorkflow, setAgentStatus, addLog } = get()
        const ts = new Date().toISOString()

        switch (event.type) {
          case 'workflow.queued':
          case 'workflow.started':
          case 'workflow.completed':
          case 'workflow.cancelled':
          case 'workflow.approved': {
            const id = event.workflow_id
            if (id) {
              upsertWorkflow({
                id,
                status: event.status as WorkflowStatus,
                confidence: event.confidence as number | undefined,
              })
            }
            addLog({ ts, message: `[${event.type}] workflow ${event.workflow_id}`, level: 'info', workflow_id: event.workflow_id })
            break
          }
          case 'agent.started':
          case 'agent.completed':
          case 'agent.failed': {
            const wid = event.workflow_id as string
            const agentName = event.agent as string
            if (wid && agentName) {
              setAgentStatus(wid, {
                name: agentName,
                status: event.type === 'agent.started' ? 'running' : event.type === 'agent.completed' ? 'completed' : 'failed',
                duration_ms: event.duration_ms as number | undefined,
              })
            }
            break
          }
          case 'log': {
            addLog({
              ts,
              message: event.message as string,
              level: (event.level as LogEntry['level']) || 'info',
              workflow_id: event.workflow_id,
            })
            break
          }
        }
      },

      sidebarOpen: true,
      setSidebarOpen: (v) => set({ sidebarOpen: v }),
    })),
    { name: 'nexus-store' }
  )
)
