import { useState } from 'react'
import SidebarHeader from './SidebarHeader'
import SidebarNav from './SidebarNav'
import SidebarFooter from './SidebarFooter'

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false)

  return (
    <aside
      className={`
        bg-haven-surface flex flex-col border-r border-haven-border
        transition-all duration-300 ease-in-out
        ${collapsed ? 'w-14 min-w-[56px] px-2 py-5' : 'w-[220px] min-w-[220px] px-3 py-5'}
      `}
    >
      <SidebarHeader collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      <SidebarNav collapsed={collapsed} />
      <SidebarFooter collapsed={collapsed} />
    </aside>
  )
}
