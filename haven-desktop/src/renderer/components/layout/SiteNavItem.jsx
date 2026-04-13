import { useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { useCameras } from '../../hooks/useCameras'

export default function SiteNavItem({ site, collapsed }) {
  const [expanded, setExpanded] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const { cameras } = useCameras(site.id)

  const isActive = location.pathname === `/sites/${site.id}` ||
    location.pathname.startsWith(`/sites/${site.id}/`)

  function handleClick() {
    navigate(`/sites/${site.id}`)
    if (!collapsed) setExpanded(prev => !prev)
  }

  if (collapsed) {
    return (
      <div
        className={`flex items-center justify-center p-2 rounded-md mb-0.5 cursor-pointer transition-colors duration-150 ${isActive ? 'bg-haven-accent/15 border border-haven-accent/30' : 'hover:bg-haven-surface-raised border border-transparent'}`}
        onClick={() => navigate(`/sites/${site.id}`)}
        title={site.name}
      >
        <svg className="w-4 h-4 text-haven-text-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 21h19.5m-18-18v18m10.5-18v18m6-13.5V21M6.75 6.75h.75m-.75 3h.75m-.75 3h.75m3-6h.75m-.75 3h.75m-.75 3h.75M6.75 21v-3.375c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125V21M3 3h12m-.75 4.5H21m-3.75 3H21m-3.75 3H21" />
        </svg>
      </div>
    )
  }

  return (
    <div className="mb-0.5">
      <div
        className={`flex items-center gap-2 rounded-md cursor-pointer transition-colors duration-150 px-2 py-1.5 ${isActive ? 'bg-haven-accent/15 border border-haven-accent/30' : 'hover:bg-haven-surface-raised border border-transparent'}`}
        onClick={handleClick}
      >
        <svg className={`w-3 h-3 text-haven-text-muted transition-transform ${expanded ? 'rotate-90' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
        </svg>
        <span className="flex-1 text-sm text-haven-text overflow-hidden text-ellipsis whitespace-nowrap">
          {site.name}
        </span>
        <span className="text-[10px] bg-haven-surface-raised text-haven-text-muted px-1.5 py-0.5 rounded-full">
          {cameras.length}
        </span>
      </div>

      {/* Camera sub-items */}
      {expanded && (
        <div className="ml-5 mt-0.5">
          {cameras.map(cam => {
            const camActive = location.pathname === `/sites/${site.id}/cameras/${cam.id}`
            return (
              <div
                key={cam.id}
                className={`flex items-center gap-2 px-2 py-1 rounded-md cursor-pointer text-xs transition-colors ${camActive ? 'text-haven-accent bg-haven-accent/10' : 'text-haven-text-muted hover:text-haven-text hover:bg-haven-surface-raised'}`}
                onClick={(e) => {
                  e.stopPropagation()
                  navigate(`/sites/${site.id}/cameras/${cam.id}`)
                }}
              >
                <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${cam.status === 'online' ? 'bg-haven-success' : 'bg-haven-text-muted'}`} />
                <span className="overflow-hidden text-ellipsis whitespace-nowrap">{cam.name}</span>
              </div>
            )
          })}
          {cameras.length === 0 && (
            <span className="text-haven-text-muted text-[11px] px-2 py-1 block">No cameras</span>
          )}
        </div>
      )}
    </div>
  )
}
