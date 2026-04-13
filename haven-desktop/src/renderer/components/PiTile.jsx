import { useState, useEffect } from 'react'
import { useApp } from '../context/AppContext'
import StatusBadge from './StatusBadge'
import ServiceControls from './ServiceControls'

const statusRingColor = {
  online: 'ring-haven-success/40',
  offline: 'ring-haven-text-muted/30',
  unknown: 'ring-yellow-500/30',
}

export default function PiTile({ pi }) {
  const { setSelectedPiId } = useApp()
  const [streamError, setStreamError] = useState(false)
  const [streamUrl, setStreamUrl] = useState(null)

  useEffect(() => {
    window.haven.getStreamUrl(pi.id).then(setStreamUrl)
  }, [pi.id])

  const stats = pi.stats || {}
  const cpuTemp = stats.cpu_temp_c != null ? `${stats.cpu_temp_c.toFixed(1)}°C` : '\u2014'
  const cpuPct  = stats.cpu_percent != null ? `${stats.cpu_percent.toFixed(0)}%` : '\u2014'
  const memPct  = stats.memory_percent != null ? `${stats.memory_percent.toFixed(0)}%` : '\u2014'
  const fps     = stats.inference_fps != null ? `${stats.inference_fps.toFixed(1)} fps` : '\u2014'

  return (
    <div
      className="bg-haven-surface border border-haven-border rounded-[10px] overflow-hidden flex flex-col
        cursor-pointer transition-all duration-200
        hover:shadow-lg hover:shadow-black/30 hover:-translate-y-0.5 hover:border-haven-text-muted/50"
      onClick={() => setSelectedPiId(pi.id)}
    >
      {/* Header */}
      <div className="px-3.5 pt-3 pb-2 border-b border-haven-surface-raised">
        <div className="flex items-center justify-between mb-0.5">
          <span className="text-haven-text font-semibold text-sm">{pi.name}</span>
          <StatusBadge status={pi.status} />
        </div>
        <span className="text-haven-text-muted text-[11px]">{pi.ip}:{pi.port}</span>
      </div>

      {/* Camera feed with status ring */}
      <div className={`relative w-full aspect-video bg-haven-bg overflow-hidden ring-2 ring-inset ${statusRingColor[pi.status] || statusRingColor.unknown}`}>
        {pi.status === 'online' && !streamError && streamUrl ? (
          <img
            src={streamUrl}
            alt="Live feed"
            className="w-full h-full object-cover block"
            onError={() => setStreamError(true)}
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center text-gray-600 text-[13px]">
            {pi.status === 'offline' ? 'Camera Offline' : 'Feed Unavailable'}
          </div>
        )}
      </div>

      {/* Stats row */}
      <div className="flex border-b border-haven-surface-raised">
        <Stat label="CPU" value={cpuPct} />
        <Stat label="RAM" value={memPct} />
        <Stat label="Temp" value={cpuTemp} />
        <Stat label="FPS" value={fps} />
      </div>

      {/* Service controls */}
      <div className="px-3 py-2" onClick={e => e.stopPropagation()}>
        <ServiceControls piId={pi.id} />
      </div>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div className="flex-1 flex flex-col items-center py-1.5 px-1 border-r border-haven-surface-raised last:border-r-0">
      <span className="text-haven-text-muted text-[10px] uppercase tracking-wide">{label}</span>
      <span className="text-haven-text text-[13px] font-semibold mt-px">{value}</span>
    </div>
  )
}
