import { useState, useEffect } from 'react'
import { useApp } from '../context/AppContext'
import StatusBadge from './StatusBadge'
import ServiceControls from './ServiceControls'
import ViolationLog from './ViolationLog'

export default function CameraDetail() {
  const { pis, selectedPiId, setSelectedPiId } = useApp()
  const pi = pis[selectedPiId]
  const [streamUrl, setStreamUrl] = useState(null)
  const [streamError, setStreamError] = useState(false)

  useEffect(() => {
    if (!selectedPiId) return
    setStreamError(false)
    window.haven.getStreamUrl(selectedPiId).then(setStreamUrl)
  }, [selectedPiId])

  if (!pi) {
    return (
      <div className="flex-1 flex items-center justify-center text-haven-text-muted">
        <p>Camera not found.</p>
        <button
          className="ml-4 text-haven-accent hover:underline bg-transparent border-none cursor-pointer"
          onClick={() => setSelectedPiId(null)}
        >
          Back to Dashboard
        </button>
      </div>
    )
  }

  const stats = pi.stats || {}
  const cpuTemp = stats.cpu_temp_c != null ? `${stats.cpu_temp_c.toFixed(1)}°C` : '\u2014'
  const cpuPct  = stats.cpu_percent != null ? `${stats.cpu_percent.toFixed(0)}%` : '\u2014'
  const memPct  = stats.memory_percent != null ? `${stats.memory_percent.toFixed(0)}%` : '\u2014'
  const fps     = stats.inference_fps != null ? `${stats.inference_fps.toFixed(1)}` : '\u2014'

  return (
    <div className="flex-1 overflow-y-auto p-5 flex flex-col gap-5 min-w-0">
      {/* Top bar: back button + camera info */}
      <div className="flex items-center gap-4">
        <button
          className="flex items-center gap-1.5 text-haven-text-muted hover:text-haven-text bg-transparent border-none cursor-pointer text-sm transition-colors"
          onClick={() => setSelectedPiId(null)}
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
          </svg>
          Back
        </button>

        <div className="flex-1 flex items-center gap-3">
          <h2 className="text-haven-text text-xl font-bold m-0">{pi.name}</h2>
          <StatusBadge status={pi.status} />
        </div>

        <span className="text-haven-text-muted text-sm">{pi.ip}:{pi.port}</span>
      </div>

      {/* Main content: stream + stats side panel */}
      <div className="flex gap-5 min-h-0">
        {/* Stream view */}
        <div className="flex-[2] min-w-0">
          <div className="relative w-full aspect-video bg-haven-bg rounded-lg overflow-hidden border border-haven-border">
            {pi.status === 'online' && !streamError && streamUrl ? (
              <img
                src={streamUrl}
                alt="Live feed"
                className="w-full h-full object-cover block"
                onError={() => setStreamError(true)}
              />
            ) : (
              <div className="absolute inset-0 flex items-center justify-center text-gray-600 text-base">
                {pi.status === 'offline' ? 'Camera Offline' : 'Feed Unavailable'}
              </div>
            )}
          </div>
        </div>

        {/* Stats + Controls panel */}
        <div className="flex-[0.8] flex flex-col gap-4 min-w-[200px]">
          {/* Stats cards */}
          <div className="grid grid-cols-2 gap-3">
            <DetailStat label="CPU" value={cpuPct} warn={stats.cpu_percent > 80} />
            <DetailStat label="RAM" value={memPct} warn={stats.memory_percent > 80} />
            <DetailStat label="Temp" value={cpuTemp} warn={stats.cpu_temp_c > 70} />
            <DetailStat label="FPS" value={fps} unit="fps" />
          </div>

          {/* Service controls */}
          <div className="bg-haven-surface border border-haven-border rounded-lg p-3">
            <div className="text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold mb-2">
              Service Controls
            </div>
            <ServiceControls piId={pi.id} />
          </div>
        </div>
      </div>

      {/* Per-camera violation log */}
      <div className="flex flex-col gap-2 flex-1 min-h-[200px]">
        <div className="text-[#8b949e] text-xs font-semibold uppercase tracking-wide">
          Violations for {pi.name}
        </div>
        <ViolationLog piId={pi.id} maxRows={200} />
      </div>
    </div>
  )
}

function DetailStat({ label, value, unit, warn }) {
  return (
    <div className={`
      bg-haven-surface border rounded-lg p-3 flex flex-col items-center
      ${warn ? 'border-haven-danger/40 bg-haven-danger/5' : 'border-haven-border'}
    `}>
      <span className="text-haven-text-muted text-[10px] uppercase tracking-wide">{label}</span>
      <span className={`text-2xl font-bold mt-1 ${warn ? 'text-haven-danger' : 'text-haven-text'}`}>
        {value}
      </span>
      {unit && <span className="text-haven-text-muted text-[10px]">{unit}</span>}
    </div>
  )
}
