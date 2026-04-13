export default function CameraStats({ stats = {} }) {
  const cpuTemp = stats.temp != null ? `${stats.temp.toFixed(1)}` : '\u2014'
  const cpuPct  = stats.cpu != null ? `${stats.cpu.toFixed(0)}%` : '\u2014'
  const memPct  = stats.ram != null ? `${stats.ram.toFixed(0)}%` : '\u2014'
  const fps     = stats.fps != null ? `${stats.fps.toFixed(1)}` : '\u2014'

  return (
    <div className="flex border-b border-haven-surface-raised">
      <Stat label="CPU" value={cpuPct} />
      <Stat label="RAM" value={memPct} />
      <Stat label="Temp" value={cpuTemp} unit="\u00B0C" />
      <Stat label="FPS" value={fps} />
    </div>
  )
}

function Stat({ label, value, unit = '' }) {
  return (
    <div className="flex-1 flex flex-col items-center py-1.5 px-1 border-r border-haven-surface-raised last:border-r-0">
      <span className="text-haven-text-muted text-[10px] uppercase tracking-wide">{label}</span>
      <span className="text-haven-text text-[13px] font-semibold mt-px">{value}{unit && value !== '\u2014' ? unit : ''}</span>
    </div>
  )
}
