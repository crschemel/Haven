import { useNavigate } from 'react-router-dom'
import { useCameras } from '../../hooks/useCameras'
import { useViolations } from '../../hooks/useViolations'

export default function SiteCard({ site }) {
  const navigate = useNavigate()
  const { cameras } = useCameras(site.id)
  const { violations } = useViolations({ siteId: site.id })

  const onlineCount = cameras.filter(c => c.status === 'online').length
  const totalCount = cameras.length
  const todayViolations = violations.filter(v => {
    const d = new Date(v.timestamp)
    return d.toDateString() === new Date().toDateString()
  })

  // Status: green = all online, yellow = some, red = all offline
  let statusColor = 'bg-haven-text-muted'
  if (totalCount > 0) {
    if (onlineCount === totalCount) statusColor = 'bg-haven-success'
    else if (onlineCount > 0) statusColor = 'bg-yellow-500'
    else statusColor = 'bg-haven-danger'
  }

  return (
    <div
      className="bg-haven-surface border border-haven-border rounded-lg p-4 cursor-pointer transition-all duration-200 hover:shadow-lg hover:shadow-black/20 hover:-translate-y-0.5 hover:border-haven-text-muted/50"
      onClick={() => navigate(`/sites/${site.id}`)}
    >
      <div className="flex items-center gap-3 mb-3">
        <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${statusColor}`} />
        <h3 className="text-haven-text font-semibold text-base m-0 flex-1 truncate">{site.name}</h3>
      </div>

      {site.address && (
        <p className="text-haven-text-muted text-xs mb-3 truncate">{site.address}</p>
      )}

      <div className="flex gap-4">
        <MiniStat label="Cameras" value={totalCount} />
        <MiniStat label="Online" value={onlineCount} accent={onlineCount > 0 ? 'text-haven-success' : undefined} />
        <MiniStat label="Violations" value={todayViolations.length} accent={todayViolations.length > 0 ? 'text-haven-danger' : undefined} />
      </div>
    </div>
  )
}

function MiniStat({ label, value, accent }) {
  return (
    <div className="flex flex-col">
      <span className={`text-lg font-bold ${accent || 'text-haven-text'}`}>{value}</span>
      <span className="text-haven-text-muted text-[10px] uppercase tracking-wide">{label}</span>
    </div>
  )
}
