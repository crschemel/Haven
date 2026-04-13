import { useParams } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useCameras } from '../hooks/useCameras'
import { useViolations } from '../hooks/useViolations'
import PageHeader from '../components/ui/PageHeader'
import StatCard from '../components/ui/StatCard'
import CameraTile from '../components/cameras/CameraTile'
import ViolationLog from '../components/violations/ViolationLog'

export default function SiteDashboard() {
  const { siteId } = useParams()
  const { cameras } = useCameras(siteId)
  const { violations } = useViolations({ siteId })
  const [site, setSite] = useState(null)

  useEffect(() => {
    window.haven.sites.get(siteId).then(setSite).catch(() => {})
  }, [siteId])

  const onlineCount = cameras.filter(c => c.status === 'online').length
  const todayViolations = violations.filter(v => {
    const d = new Date(v.timestamp)
    return d.toDateString() === new Date().toDateString()
  })

  const siteName = site?.name || 'Site'

  return (
    <>
      <PageHeader
        title={siteName}
        breadcrumbs={[
          { label: 'All Sites', to: '/sites' },
          { label: siteName },
        ]}
      />

      {/* Stats row */}
      <div className="flex gap-3 flex-wrap">
        <StatCard label="Cameras" value={cameras.length} icon={CameraIcon} />
        <StatCard label="Online" value={onlineCount} accent="text-haven-success" accentBg="bg-haven-success/10" icon={OnlineIcon} />
        <StatCard
          label="Violations Today"
          value={todayViolations.length}
          accent={todayViolations.length > 0 ? 'text-haven-danger' : undefined}
          accentBg={todayViolations.length > 0 ? 'bg-haven-danger/10' : undefined}
          icon={AlertIcon}
        />
      </div>

      {/* Camera grid */}
      {cameras.length === 0 ? (
        <div className="flex-1 flex flex-col items-center justify-center gap-2">
          <p className="text-haven-text text-lg font-semibold m-0">No cameras at this site.</p>
          <p className="text-haven-text-muted text-[13px] m-0">
            Go to <strong>Settings &gt; Cameras</strong> to add cameras.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-4">
          {cameras.map(cam => (
            <CameraTile key={cam.id} camera={cam} siteId={siteId} />
          ))}
        </div>
      )}

      {/* Violation log for this site */}
      {cameras.length > 0 && (
        <div className="flex flex-col gap-2 min-h-[200px] max-h-[400px]">
          <div className="text-[#8b949e] text-xs font-semibold uppercase tracking-wide">
            Recent Violations
          </div>
          <ViolationLog siteId={siteId} maxRows={50} />
        </div>
      )}
    </>
  )
}

function CameraIcon() {
  return (
    <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-9a2.25 2.25 0 00-2.25-2.25h-9A2.25 2.25 0 002.25 7.5v9a2.25 2.25 0 002.25 2.25z" />
    </svg>
  )
}

function OnlineIcon() {
  return (
    <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  )
}

function AlertIcon() {
  return (
    <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
    </svg>
  )
}
