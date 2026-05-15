import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import WorkflowDetail from './pages/WorkflowDetail'
import IncidentExplorer from './pages/IncidentExplorer'
import MemoryExplorer from './pages/MemoryExplorer'
import ActivityMonitor from './pages/ActivityMonitor'
import { useWebSocket } from './hooks/useWebSocket'

function App() {
  // Global websocket for notifications and status updates
  useWebSocket()

  return (
    <Router>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="workflow/:id" element={<WorkflowDetail />} />
          <Route path="incidents" element={<IncidentExplorer />} />
          <Route path="memory" element={<MemoryExplorer />} />
          <Route path="activity" element={<ActivityMonitor />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Router>
  )
}

export default App
