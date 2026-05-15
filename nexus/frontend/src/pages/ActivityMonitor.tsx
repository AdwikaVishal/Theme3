import { Activity, Cpu, Server, Zap } from 'lucide-react'

export default function ActivityMonitor() {
  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold text-white">Agent Activity Monitor</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <AgentStatusCard name="Orchestrator" status="idle" load={2} uptime="12d 4h" />
        <AgentStatusCard name="MetricsAgent" status="active" load={45} uptime="3d 1h" />
        <AgentStatusCard name="ErrorAgent" status="idle" load={0} uptime="1d 22h" />
      </div>

      <div className="card">
        <h3 className="section-title">Global Task Queue</h3>
        <div className="space-y-4 mt-6">
          <div className="flex items-center justify-between p-4 bg-surface-200 rounded-xl border border-white/5">
            <div className="flex items-center gap-4">
              <div className="p-2 bg-brand-500/10 text-brand-400 rounded-lg animate-pulse"><Zap size={18} /></div>
              <div>
                <div className="text-sm font-medium text-white">run_workflow:pd-incident-9283</div>
                <div className="text-xs text-gray-500">Worker: node-01 | Queue: workflows</div>
              </div>
            </div>
            <span className="text-xs font-mono text-gray-400">Processing...</span>
          </div>
        </div>
      </div>
    </div>
  )
}

function AgentStatusCard({ name, status, load, uptime }: any) {
  return (
    <div className="card flex items-center justify-between">
      <div className="flex items-center gap-4">
        <div className={`p-3 rounded-xl ${status === 'active' ? 'bg-green-500/10 text-green-400' : 'bg-surface-300 text-gray-500'}`}>
          <Cpu size={24} />
        </div>
        <div>
          <h3 className="font-bold text-white">{name}</h3>
          <p className="text-xs text-gray-500">{uptime} uptime</p>
        </div>
      </div>
      <div className="text-right">
        <div className="text-sm font-bold text-white">{load}%</div>
        <div className="text-[10px] text-gray-500 uppercase font-bold tracking-tighter">Load</div>
      </div>
    </div>
  )
}
