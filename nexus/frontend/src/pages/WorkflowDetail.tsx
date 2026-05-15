import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useNexusStore } from '../store/nexus.store'
import { 
  Activity,
  Zap, 
  Terminal, 
  ShieldCheck, 
  Cpu, 
  Search, 
  Share2, 
  CheckCircle2, 
  AlertCircle,
  Clock,
  Play,
  RotateCcw,
  UserCheck
} from 'lucide-react'
import { clsx } from 'clsx'
import { format } from 'date-fns'

export default function WorkflowDetail() {
  const { id } = useParams<{ id: string }>()
  const { workflows, logs, agentStatuses } = useNexusStore()
  
  const { data: workflow, refetch } = useQuery({
    queryKey: ['workflow', id],
    queryFn: () => api.workflows.get(id!),
    enabled: !!id,
  })

  // Local state for the current workflow if not in store
  const currentWorkflow = workflows[id!] || workflow

  const approveMutation = useMutation({
    mutationFn: ({ approved }: { approved: boolean }) => api.workflows.approve(id!, approved, 'Nexus User'),
    onSuccess: () => refetch()
  })

  if (!currentWorkflow) return <div className="p-8 text-gray-500 animate-pulse">Loading workflow context...</div>

  const activeLogs = logs.filter(l => l.workflow_id === id)

  return (
    <div className="max-w-7xl mx-auto space-y-8 animate-fade-in">
      {/* Header Info */}
      <div className="flex flex-col md:flex-row justify-between gap-6">
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            <Link to="/incidents" className="text-gray-500 hover:text-white transition-colors">
              <RotateCcw size={18} />
            </Link>
            <h1 className="text-2xl font-bold text-white tracking-tight">{currentWorkflow.title}</h1>
            <StatusBadge status={currentWorkflow.status} />
          </div>
          <div className="flex items-center gap-6 text-sm text-gray-400">
            <span className="flex items-center gap-2"><Clock size={14} /> Started {format(new Date(currentWorkflow.created_at), 'HH:mm:ss')}</span>
            <span className="flex items-center gap-2"><Zap size={14} /> Source: {currentWorkflow.source}</span>
            <span className="flex items-center gap-2 font-mono text-xs bg-surface-200 px-2 py-0.5 rounded border border-white/5">{id?.slice(0, 8)}</span>
          </div>
        </div>

        <div className="flex gap-3 h-fit self-end">
          <button className="btn-ghost flex items-center gap-2">
            <Share2 size={16} /> Share Trace
          </button>
          {currentWorkflow.status === 'waiting_approval' && (
            <div className="flex gap-2">
               <button 
                 onClick={() => approveMutation.mutate({ approved: false })}
                 className="px-4 py-2 bg-red-500/10 text-red-400 font-semibold rounded-lg border border-red-500/20 hover:bg-red-500/20 transition-all"
               >
                 Reject
               </button>
               <button 
                 onClick={() => approveMutation.mutate({ approved: true })}
                 className="px-4 py-2 bg-green-500/10 text-green-400 font-semibold rounded-lg border border-green-500/20 hover:bg-green-500/20 transition-all shadow-lg shadow-green-900/20"
               >
                 Approve Action
               </button>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Col: Agents & Execution Graph */}
        <div className="lg:col-span-2 space-y-8">
          {/* Agent Activity Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <AgentCard name="metrics_agent" label="Metrics Analyst" icon={<Activity size={18} />} id={id!} />
            <AgentCard name="error_agent" label="Error Forensics" icon={<AlertCircle size={18} />} id={id!} />
            <AgentCard name="deploy_agent" label="Deploy Investigator" icon={<RotateCcw size={18} />} id={id!} />
            <AgentCard name="synthesis_agent" label="Chief Synthesizer" icon={<Cpu size={18} />} id={id!} />
          </div>

          {/* Root Cause Card */}
          <div className="card bg-brand-500/5 border-brand-500/20">
            <div className="flex items-center gap-3 mb-4">
               <div className="p-2 rounded-lg bg-brand-500 text-white shadow-lg glow-brand"><Search size={20} /></div>
               <h3 className="text-lg font-bold text-white tracking-tight">Autonomous RCA Summary</h3>
            </div>
            <div className="p-6 bg-surface/50 rounded-xl border border-white/5 min-h-[120px] relative overflow-hidden">
               {currentWorkflow.rca_summary ? (
                 <div className="prose prose-invert prose-sm max-w-none text-gray-300 leading-relaxed italic">
                   {currentWorkflow.rca_summary}
                 </div>
               ) : (
                 <div className="flex flex-col items-center justify-center h-full text-gray-500 italic space-y-2">
                   <div className="flex gap-1">
                      <span className="w-1.5 h-1.5 rounded-full bg-brand-500 animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-brand-500 animate-bounce" style={{ animationDelay: '200ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-brand-500 animate-bounce" style={{ animationDelay: '400ms' }} />
                   </div>
                   Analysis in progress...
                 </div>
               )}
               {currentWorkflow.confidence && (
                 <div className="absolute top-4 right-4 flex flex-col items-end">
                    <span className="text-[10px] uppercase tracking-widest text-gray-500 font-bold mb-1">Confidence</span>
                    <span className="text-xl font-black text-brand-400">{Math.round(currentWorkflow.confidence * 100)}%</span>
                 </div>
               )}
            </div>
          </div>
        </div>

        {/* Right Col: Live Logs & Timeline */}
        <div className="flex flex-col gap-8 h-full">
          <div className="card flex-1 flex flex-col min-h-[500px] max-h-[800px]">
            <div className="flex items-center justify-between mb-4">
              <h3 className="section-title mb-0 flex items-center gap-2"><Terminal size={14} /> Live System Logs</h3>
              <div className="flex items-center gap-2 px-2 py-0.5 rounded-full bg-green-500/10 text-[10px] text-green-400 font-bold uppercase tracking-tighter animate-pulse">
                 Streaming
              </div>
            </div>
            <div className="flex-1 overflow-y-auto bg-surface-200/50 rounded-lg p-4 font-mono text-[11px] leading-6 custom-scrollbar space-y-1">
               {activeLogs.length > 0 ? activeLogs.map((log, i) => (
                 <div key={i} className={clsx(
                   "flex gap-3",
                   log.level === 'error' ? "text-red-400" : 
                   log.level === 'success' ? "text-green-400" : 
                   log.level === 'warn' ? "text-yellow-400" : "text-gray-400"
                 )}>
                   <span className="text-gray-600 shrink-0">[{format(new Date(log.ts), 'HH:mm:ss')}]</span>
                   <span className="break-all">{log.message}</span>
                 </div>
               )) : (
                 <div className="text-gray-600 italic">Waiting for execution logs...</div>
               )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function AgentCard({ name, label, icon, id }: { name: string, label: string, icon: React.ReactNode, id: string }) {
  const { agentStatuses } = useNexusStore()
  const status = agentStatuses[`${id}:${name}`]

  return (
    <div className={clsx(
      "p-4 rounded-xl border transition-all duration-300",
      status?.status === 'running' ? "bg-brand-500/10 border-brand-500/40 glow-brand" :
      status?.status === 'completed' ? "bg-green-500/5 border-green-500/20" :
      status?.status === 'failed' ? "bg-red-500/5 border-red-500/20" :
      "bg-surface-100 border-white/5 opacity-50"
    )}>
      <div className="flex justify-between items-start mb-3">
        <div className="p-2 rounded-lg bg-surface-300 text-gray-400">
          {icon}
        </div>
        <div className="flex flex-col items-end">
           {status?.status === 'running' && <div className="w-2 h-2 rounded-full bg-brand-500 animate-ping" />}
           {status?.status === 'completed' && <CheckCircle2 size={16} className="text-green-400" />}
           {status?.status === 'failed' && <AlertCircle size={16} className="text-red-400" />}
        </div>
      </div>
      <div className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-1">{name.replace('_', ' ')}</div>
      <div className="text-sm font-semibold text-white mb-2">{label}</div>
      {status?.duration_ms && (
        <div className="text-[10px] text-gray-500 flex items-center gap-1">
          <Clock size={10} /> {status.duration_ms}ms
        </div>
      )}
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const classes = {
    pending: "badge-pending",
    running: "badge-running",
    waiting_approval: "bg-accent-yellow/20 text-yellow-400 ring-1 ring-yellow-500/30",
    completed: "badge-done",
    failed: "badge-failed",
    recovered: "bg-accent-cyan/20 text-accent-cyan ring-1 ring-cyan-500/30",
    cancelled: "badge-pending"
  }[status] || "badge-pending"

  return <span className={clsx("badge capitalize", classes)}>{status.replace('_', ' ')}</span>
}

