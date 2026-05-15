/**
 * NEXUS — API Client
 * React Query-compatible typed API layer with automatic retry and auth headers.
 */
import { QueryClient } from '@tanstack/react-query'

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
})

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.text()
    throw new Error(err || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

// ─── Workflows ────────────────────────────────────────────────────────────────

export const api = {
  workflows: {
    list: (params?: { limit?: number; status?: string }) => {
      const q = new URLSearchParams()
      if (params?.limit) q.set('limit', String(params.limit))
      if (params?.status) q.set('status_filter', params.status)
      return request<{ total: number; workflows: any[] }>(`/workflows?${q}`)
    },
    get: (id: string) => request<any>(`/workflows/${id}`),
    trigger: (body: { title: string; service: string; severity: string; source?: string }) =>
      request<{ workflow_id: string; status: string }>('/workflows', {
        method: 'POST',
        body: JSON.stringify(body),
      }),
    approve: (id: string, approved: boolean, approver: string) =>
      request(`/workflows/${id}/approve`, {
        method: 'POST',
        body: JSON.stringify({ approved, approver }),
      }),
    cancel: (id: string) => request(`/workflows/${id}`, { method: 'DELETE' }),
  },
  dashboard: {
    stats: () => request<any>('/dashboard/stats'),
    incidents: (limit = 20) => request<any[]>(`/dashboard/incidents?limit=${limit}`),
    search: (q: string) => request<any[]>(`/dashboard/search?q=${encodeURIComponent(q)}`),
  },
  health: {
    check: () => request<any>('/health'),
    ready: () => request<any>('/health/ready'),
  },
}

// ─── WebSocket Hook ───────────────────────────────────────────────────────────

const WS_BASE = import.meta.env.VITE_WS_URL ?? 'ws://localhost:8000'

export function createWorkflowSocket(workflowId?: string): WebSocket {
  const url = workflowId ? `${WS_BASE}/ws/workflow/${workflowId}` : `${WS_BASE}/ws`
  return new WebSocket(url)
}
