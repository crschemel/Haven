import { useLocation, useNavigate } from 'react-router-dom'
import { useSites } from '../../hooks/useSites'
import SiteNavItem from './SiteNavItem'

export default function SidebarNav({ collapsed }) {
  const { sites } = useSites()
  const location = useLocation()
  const navigate = useNavigate()
  const allSitesActive = location.pathname === '/sites'

  return (
    <div className="flex-1 overflow-y-auto">
      {/* All Sites link */}
      <div
        className={`flex items-center gap-2 rounded-md mb-1 cursor-pointer transition-colors duration-150 ${collapsed ? 'justify-center p-2' : 'px-2 py-1.5'} ${allSitesActive ? 'bg-haven-accent/15 border border-haven-accent/30' : 'hover:bg-haven-surface-raised border border-transparent'}`}
        onClick={() => navigate('/sites')}
        title={collapsed ? 'All Sites' : undefined}
      >
        <svg className="w-4 h-4 text-haven-text-muted flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z" />
        </svg>
        {!collapsed && <span className="text-sm text-haven-text">All Sites</span>}
      </div>

      {/* Divider */}
      <div className="border-b border-haven-border my-2" />

      {/* Site list */}
      {sites.length === 0 && !collapsed && (
        <p className="text-haven-text-muted text-[13px] px-2">No sites yet.</p>
      )}
      {sites.map(site => (
        <SiteNavItem key={site.id} site={site} collapsed={collapsed} />
      ))}
    </div>
  )
}
