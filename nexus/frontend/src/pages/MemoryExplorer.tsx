import { Search, Brain, History } from 'lucide-react'

export default function MemoryExplorer() {
  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-white">Semantic Memory</h1>
        <div className="relative w-96">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" size={18} />
          <input 
            type="text" 
            placeholder="Search episodic memory..." 
            className="w-full bg-surface-200 border border-white/5 rounded-xl py-2 pl-10 pr-4 text-sm text-white focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div className="card space-y-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-brand-500/10 text-brand-400 rounded-lg"><Brain size={20} /></div>
            <h3 className="font-bold text-white uppercase tracking-wider text-xs">Vector Clusters</h3>
          </div>
          <div className="h-64 bg-surface-300/30 rounded-xl border border-white/5 flex items-center justify-center text-gray-500 italic text-sm">
            Interactive embedding visualization coming soon
          </div>
        </div>

        <div className="card space-y-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-accent-purple/10 text-accent-purple rounded-lg"><History size={20} /></div>
            <h3 className="font-bold text-white uppercase tracking-wider text-xs">Recently Learned</h3>
          </div>
          <div className="space-y-3">
            {[1,2,3].map(i => (
              <div key={i} className="p-3 bg-white/5 rounded-lg border border-white/5">
                <div className="text-sm font-medium text-white mb-1">Service Degradation Pattern #{i}</div>
                <div className="text-xs text-gray-500">Learned from incident-af82... Correlation confirmed across 3 occurrences.</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
