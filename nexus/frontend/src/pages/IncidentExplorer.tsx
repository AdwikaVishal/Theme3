import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { AlertTriangle, ChevronRight, Clock } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatDistanceToNow } from 'date-fns'

export default function IncidentExplorer() {
  const { data } = useQuery({ queryKey: ['incidents'], queryFn: () => api.dashboard.incidents() })

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-white">Incident Explorer</h1>
      <div className="grid gap-4">
        {data?.map((incident: any) => (
          <div key={incident.id} className="card hover:border-white/10 transition-colors">
            <div className="flex justify-between items-start">
              <div className="flex gap-4">
                <div className={`p-2 rounded-lg ${incident.severity === 'P1' ? 'bg-red-500/10 text-red-400' : 'bg-yellow-500/10 text-yellow-400'}`}>
                  <AlertTriangle size={20} />
                </div>
                <div>
                  <h3 className="text-lg font-semibold text-white">{incident.title}</h3>
                  <p className="text-sm text-gray-400 mt-1">{incident.summary}</p>
                  <div className="flex gap-3 mt-3 text-xs text-gray-500">
                    <span className="flex items-center gap-1"><Clock size={12} /> {formatDistanceToNow(new Date(incident.created_at))} ago</span>
                    <span>•</span>
                    <span className="uppercase tracking-widest font-bold text-brand-400">{incident.outcome}</span>
                  </div>
                </div>
              </div>
              <button className="text-gray-600 hover:text-white">
                <ChevronRight size={20} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
