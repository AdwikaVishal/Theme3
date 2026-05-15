import { Outlet, NavLink, Link } from 'react-router-dom'
import { 
  LayoutDashboard, 
  Activity, 
  History, 
  Brain, 
  Terminal, 
  Settings, 
  Zap, 
  AlertTriangle,
  Menu,
  X
} from 'lucide-react'
import { useNexusStore } from '../store/nexus.store'
import { clsx } from 'clsx'

export default function Layout() {
  const { sidebarOpen, setSidebarOpen, wsConnected } = useNexusStore()

  return (
    <div className="flex h-screen bg-surface overflow-hidden">
      {/* Sidebar */}
      <aside 
        className={clsx(
          "bg-surface-100 border-r border-white/5 transition-all duration-300 flex flex-col z-20",
          sidebarOpen ? "w-64" : "w-20"
        )}
      >
        <div className="p-6 flex items-center gap-3">
          <div className="bg-brand-500 p-2 rounded-lg glow-brand">
            <Zap size={20} className="text-white" />
          </div>
          {sidebarOpen && (
            <span className="font-bold text-xl tracking-tight text-white">NEXUS</span>
          )}
        </div>

        <nav className="flex-1 px-4 space-y-2 mt-4">
          <NavItem to="/" icon={<LayoutDashboard size={20} />} label="Dashboard" expanded={sidebarOpen} />
          <NavItem to="/incidents" icon={<AlertTriangle size={20} />} label="Incidents" expanded={sidebarOpen} />
          <NavItem to="/activity" icon={<Activity size={20} />} label="Activity" expanded={sidebarOpen} />
          <NavItem to="/memory" icon={<Brain size={20} />} label="Memory" expanded={sidebarOpen} />
          <NavItem to="/logs" icon={<Terminal size={20} />} label="Console" expanded={sidebarOpen} />
        </nav>

        <div className="p-4 border-t border-white/5 space-y-2">
          <NavItem to="/settings" icon={<Settings size={20} />} label="Settings" expanded={sidebarOpen} />
          <div className="px-4 py-2 flex items-center gap-3">
            <div className={clsx("w-2 h-2 rounded-full", wsConnected ? "bg-green-400 animate-pulse" : "bg-red-400")} />
            {sidebarOpen && <span className="text-xs font-medium text-gray-400">{wsConnected ? 'System Live' : 'Offline'}</span>}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden relative">
        <header className="h-16 border-b border-white/5 flex items-center justify-between px-8 bg-surface/50 backdrop-blur-md sticky top-0 z-10">
          <button 
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="p-2 hover:bg-white/5 rounded-lg text-gray-400"
          >
            {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
          </button>

          <div className="flex items-center gap-4">
            <div className="flex -space-x-2">
               {/* Agent avatars placeholder */}
               {[1,2,3].map(i => (
                 <div key={i} className="w-8 h-8 rounded-full bg-surface-300 border-2 border-surface flex items-center justify-center text-[10px] font-bold">A{i}</div>
               ))}
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-8 custom-scrollbar">
          <Outlet />
        </div>
      </main>
    </div>
  )
}

function NavItem({ to, icon, label, expanded }: { to: string, icon: React.ReactNode, label: string, expanded: boolean }) {
  return (
    <NavLink 
      to={to} 
      className={({ isActive }) => clsx(
        "flex items-center gap-4 p-3 rounded-xl transition-all duration-200 group",
        isActive ? "bg-brand-500/10 text-brand-400 shadow-[inset_0_0_20px_rgba(37,99,235,0.05)]" : "text-gray-400 hover:text-white hover:bg-white/5"
      )}
    >
      <div className={clsx("transition-transform duration-200 group-hover:scale-110")}>
        {icon}
      </div>
      {expanded && <span className="font-medium">{label}</span>}
    </NavLink>
  )
}
