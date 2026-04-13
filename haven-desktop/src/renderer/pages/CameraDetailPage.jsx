import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useApp } from '../context/AppContext'
import PageHeader from '../components/ui/PageHeader'
import StatusBadge from '../components/ui/StatusBadge'
import ServiceControls from '../components/cameras/ServiceControls'
import ViolationLog from '../components/violations/ViolationLog'

export default function CameraDetailPage() {
  const { siteId, cameraId } = useParams()
  const navigate = useNavigate()
  const { cameras, stats } = useApp()
  const camera = cameras[cameraId]
  const cameraStats = stats[cameraId] || camera?.stats || {}
  const [streamUrl, setStreamUrl] = useState(null)
  const [streamError, setStreamError] = useState(false)
  const [site, setSite] = useState(null)

  useEffect(() => {
    window.haven.sites.get(siteId).then(setSite).catch(() => {})
  }, [siteId])

  useEffect(() => {
    if (!cameraId) return
    setStreamError(false)
    window.haven.cameras.getStreamUrl(cameraId).then(setStreamUrl)
  }, [cameraId])

  if (!camera) {
    return (
      <div className="flex-1 flex items-center justify-center text-haven-text-muted">
        <p>Camera not found.</p>
        <button
          className="ml-4 text-haven-accent hover:underline bg-transparent border-none cursor-pointer"
          onClick={() => navigate(`/sites/${siteId}`)}
        >
          Back to Site
        </button>
      </div>
    )
  }

  const cpu = cameraStats.cpu != null ? `${cameraStats.cpu.toFixed(0)}%` : '\u2014'
  const ram = cameraStats.ram != null ? `${cameraStats.ram.toFixed(0)}%` : '\u2014'
  const temp = cameraStats.temp != null ? `${cameraStats.temp.toFixed(1)}\u00B0C` : '\u2014'
  const fps = cameraStats.fps != null ? `${cameraStats.fps.toFixed(1)}` : '\u2014'

  const siteName = site?.name || 'Site'

  return (
    <>
      <PageHeader
        title={camera.name}
        breadcrumbs={[
          { label: 'All Sites', to: '/sites' },
          { label: siteName, to: `/sites/${siteId}` },
          { label: camera.name },
        ]}
        actions={<StatusBadge status={camera.status} />}
      />

      {/* Main content: stream + stats side panel */}
      <div className="flex gap-5 min-h-0">
        {/* Stream view */}
        <div className="flex-[2] min-w-0">
          <div className="relative w-full aspect-video bg-haven-bg rounded-lg overflow-hidden border border-haven-border">
            {camera.status === 'online' && !streamError && streamUrl ? (
              <img
                src={streamUrl}
                alt="Live feed"
                className="w-full h-full object-cover block"
                onError={() => setStreamError(true)}
              />
            ) : (
              <div className="absolute inset-0 flex items-center justify-center text-gray-600 text-base">
                {camera.status === 'offline' ? 'Camera Offline' : 'Feed Unavailable'}
              </div>
            )}
          </div>
        </div>

        {/* Stats + Controls panel */}
        <div className="flex-[0.8] flex flex-col gap-4 min-w-[200px]">
          {/* Stats cards */}
          <div className="grid grid-cols-2 gap-3">
            <DetailStat label="CPU" value={cpu} warn={cameraStats.cpu > 80} />
            <DetailStat label="RAM" value={ram} warn={cameraStats.ram > 80} />
            <DetailStat label="Temp" value={temp} warn={cameraStats.temp > 70} />
            <DetailStat label="FPS" value={fps} unit="fps" />
          </div>

          {/* Service controls */}
          <div className="bg-haven-surface border border-haven-border rounded-lg p-3">
            <div className="text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold mb-2">
              Service Controls
            </div>
            <ServiceControls cameraId={camera.id} />
          </div>
        </div>
      </div>

      {/* Per-camera violation log */}
      <div className="flex flex-col gap-2 flex-1 min-h-[200px]">
        <div className="text-[#8b949e] text-xs font-semibold uppercase tracking-wide">
          Violations for {camera.name}
        </div>
        <ViolationLog cameraId={cameraId} maxRows={200} />
      </div>
    </>
  )
}

function DetailStat({ label, value, unit, warn }) {
  return (
    <div className={`bg-haven-surface border rounded-lg p-3 flex flex-col items-center ${warn ? 'border-haven-danger/40 bg-haven-danger/5' : 'border-haven-border'}`}>
      <span className="text-haven-text-muted text-[10px] uppercase tracking-wide">{label}</span>
      <span className={`text-2xl font-bold mt-1 ${warn ? 'text-haven-danger' : 'text-haven-text'}`}>
        {value}
      </span>
      {unit && <span className="text-haven-text-muted text-[10px]">{unit}</span>}
    </div>
  )
}
