import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { 
  Activity, 
  CheckCircle2, 
  XCircle, 
  Zap, 
  TrendingUp, 
  Clock,
  ChevronRight,
  ShieldAlert
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { 
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar
} from 'recharts'
import { formatDistanceToNow } from 'date-fns'

const MOCK_CHART_DATA = [
  { name: '00:00', value: 400 },
  { name: '04:00', value: 300 },
  { name: '08:00', value: 600 },
  { name: '12:00', value: 800 },
  { name: '16:00', value: 500 },
  { name: '20:00', value: 900 },
  { name: '23:59', value: 700 },
]

export default function Dashboard() {
  const { data: stats } = useQuery({ queryKey: ['stats'], queryFn: api.dashboard.stats })
  const { data: workflows } = useQuery({ queryKey: ['workflows'], queryFn: () => api.workflows.list({ limit: 10 }) })

  return (
    <div className="space-y-8 animate-fade-in">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-white mb-2 tracking-tight">System Overview</h1>
          <p className="text-gray-400">Autonomous Operations Intelligence is <span className="text-green-400 font-medium">active</span>.</p>
        </div>
        <div className="flex gap-3">
          <button className="btn-ghost flex items-center gap-2">
            <Clock size={16} /> 24 Hours
          </button>
          <button className="btn-primary flex items-center gap-2">
            <Zap size={16} /> Trigger Drill
          </button>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard 
          label="Active Workflows" 
          value={stats?.running ?? 0} 
          icon={<Activity className="text-brand-400" />} 
          trend="+12%" 
        />
        <StatCard 
          label="Incidents Resolved" 
          value={stats?.completed ?? 0} 
          icon={<CheckCircle2 className="text-green-400" />} 
          trend="+5%" 
        />
        <StatCard 
          label="Avg Confidence" 
          value={`${((stats?.avg_confidence ?? 0) * 100).toFixed(1)}%`} 
          icon={<TrendingUp className="text-accent-cyan" />} 
        />
        <StatCard 
          label="System Health" 
          value="99.9%" 
          icon={<ShieldAlert className="text-accent-purple" />} 
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Main Chart */}
        <div className="lg:col-span-2 card">
          <div className="flex justify-between items-center mb-6">
            <h3 className="section-title mb-0">Autonomous Throughput</h3>
            <div className="flex gap-2">
               <div className="flex items-center gap-2 text-xs text-gray-400"><div className="w-2 h-2 rounded-full bg-brand-500" /> Resolved</div>
               <div className="flex items-center gap-2 text-xs text-gray-400"><div className="w-2 h-2 rounded-full bg-surface-400" /> Incoming</div>
            </div>
          </div>
          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={MOCK_CHART_DATA}>
                <defs>
                  <linearGradient id="colorValue" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2563eb" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#2563eb" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#ffffff05" vertical={false} />
                <XAxis 
                  dataKey="name" 
                  axisLine={false} 
                  tickLine={false} 
                  tick={{ fill: '#6b7280', fontSize: 12 }} 
                />
                <YAxis 
                  axisLine={false} 
                  tickLine={false} 
                  tick={{ fill: '#6b7280', fontSize: 12 }} 
                />
                <Tooltip 
                  contentStyle={{ backgroundColor: '#141725', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px' }}
                  itemStyle={{ color: '#fff' }}
                />
                <Area 
                  type="monotone" 
                  dataKey="value" 
                  stroke="#2563eb" 
                  strokeWidth={2}
                  fillOpacity={1} 
                  fill="url(#colorValue)" 
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Live Feed */}
        <div className="card overflow-hidden flex flex-col">
          <h3 className="section-title">Recent Workflows</h3>
          <div className="flex-1 space-y-4 overflow-y-auto pr-2 custom-scrollbar">
            {workflows?.workflows?.map((wf: any) => (
              <Link 
                key={wf.id} 
                to={`/workflow/${wf.id}`}
                className="group flex items-center justify-between p-3 rounded-lg hover:bg-white/5 transition-colors"
              >
                <div className="flex gap-3 items-center">
                  <div className={clsx(
                    "p-2 rounded-lg",
                    wf.status === 'completed' ? "bg-green-500/10 text-green-400" :
                    wf.status === 'failed' ? "bg-red-500/10 text-red-400" :
                    "bg-brand-500/10 text-brand-400"
                  )}>
                    <Zap size={16} />
                  </div>
                  <div>
                    <div className="text-sm font-medium text-white group-hover:text-brand-400 transition-colors line-clamp-1">{wf.title}</div>
                    <div className="text-[10px] text-gray-500 flex items-center gap-2">
                       <span>{wf.source}</span>
                       <span>•</span>
                       <span>{formatDistanceToNow(new Date(wf.created_at))} ago</span>
                    </div>
                  </div>
                </div>
                <ChevronRight size={14} className="text-gray-600 group-hover:text-gray-400" />
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function StatCard({ label, value, icon, trend }: { label: string, value: any, icon: React.ReactNode, trend?: string }) {
  return (
    <div className="card group hover:border-brand-500/30 transition-all duration-300">
      <div className="flex justify-between items-start mb-4">
        <div className="p-2 rounded-lg bg-surface-200 group-hover:bg-brand-500/10 transition-colors">
          {icon}
        </div>
        {trend && (
          <span className="text-[10px] font-bold text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full">
            {trend}
          </span>
        )}
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  )
}

function clsx(...classes: any[]) {
  return classes.filter(Boolean).join(' ');
}
