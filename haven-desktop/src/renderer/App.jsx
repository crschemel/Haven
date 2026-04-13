import { ToastProvider } from './context/ToastContext'
import { AppProvider, useApp } from './context/AppContext'
import Sidebar from './components/Sidebar'
import Dashboard from './components/Dashboard'
import CameraDetail from './components/CameraDetail'
import DevPanel from './components/DevPanel'
import ToastContainer from './components/ToastContainer'

function AppShell() {
  const { selectedPiId } = useApp()

  return (
    <div className="flex h-screen bg-haven-bg font-[-apple-system,BlinkMacSystemFont,'Segoe_UI',sans-serif] text-haven-text overflow-hidden">
      <Sidebar />
      {selectedPiId ? <CameraDetail /> : <Dashboard />}
      <DevPanel />
      <ToastContainer />
    </div>
  )
}

export default function App() {
  return (
    <ToastProvider>
      <AppProvider>
        <AppShell />
      </AppProvider>
    </ToastProvider>
  )
}
