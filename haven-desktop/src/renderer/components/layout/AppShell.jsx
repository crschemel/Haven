import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'
import DevPanel from '../DevPanel'
import ToastContainer from '../ToastContainer'

export default function AppShell() {
  return (
    <div className="flex h-screen bg-haven-bg font-[-apple-system,BlinkMacSystemFont,'Segoe_UI',sans-serif] text-haven-text overflow-hidden">
      <Sidebar />
      <main className="flex-1 overflow-y-auto p-5 flex flex-col gap-5 min-w-0">
        <Outlet />
      </main>
      <DevPanel />
      <ToastContainer />
    </div>
  )
}
