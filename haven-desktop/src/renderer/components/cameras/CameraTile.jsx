import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import StatusBadge from '../ui/StatusBadge'
import CameraStats from './CameraStats'
import ServiceControls from './ServiceControls'

const statusRingColor = {
  online: 'ring-haven-success/40',
  offline: 'ring-haven-text-muted/30',
  unknown: 'ring-yellow-500/30',
}

export default function CameraTile({ camera, siteId }) {
  const navigate = useNavigate()
  const [streamError, setStreamError] = useState(false)
  const [streamUrl, setStreamUrl] = useState(null)

  useEffect(() => {
    window.haven.cameras.getStreamUrl(camera.id).then(setStreamUrl)
  }, [camera.id])

  return (
    <div
      className="bg-haven-surface border border-haven-border rounded-[10px] overflow-hidden flex flex-col
        cursor-pointer transition-all duration-200
        hover:shadow-lg hover:shadow-black/30 hover:-translate-y-0.5 hover:border-haven-text-muted/50"
      onClick={() => navigate(`/sites/${siteId || camera.site_id}/cameras/${camera.id}`)}
    >
      {/* Header */}
      <div className="px-3.5 pt-3 pb-2 border-b border-haven-surface-raised">
        <div className="flex items-center justify-between mb-0.5">
          <span className="text-haven-text font-semibold text-sm">{camera.name}</span>
          <StatusBadge status={camera.status} />
        </div>
        <span className="text-haven-text-muted text-[11px]">{camera.ip}:{camera.port}</span>
      </div>

      {/* Camera feed with status ring */}
      <div className={`relative w-full aspect-video bg-haven-bg overflow-hidden ring-2 ring-inset ${statusRingColor[camera.status] || statusRingColor.unknown}`}>
        {camera.status === 'online' && !streamError && streamUrl ? (
          <img
            src={streamUrl}
            alt="Live feed"
            className="w-full h-full object-cover block"
            onError={() => setStreamError(true)}
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center text-gray-600 text-[13px]">
            {camera.status === 'offline' ? 'Camera Offline' : 'Feed Unavailable'}
          </div>
        )}
      </div>

      {/* Stats row */}
      <CameraStats stats={camera.stats} />

      {/* Service controls */}
      <div className="px-3 py-2" onClick={e => e.stopPropagation()}>
        <ServiceControls cameraId={camera.id} />
      </div>
    </div>
  )
}
