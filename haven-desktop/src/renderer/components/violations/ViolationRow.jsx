const PPE_LABELS = ['Hardhat', 'Safety Vest', 'Gloves', 'Goggles', 'Boots']

function formatTime(iso) {
  try {
    const d = new Date(iso)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return iso
  }
}

function missingLabel(violation) {
  const ids = violation.missing_ppe || []
  if (!ids.length) return 'Violation'
  return ids.map(id => PPE_LABELS[id] || `Class ${id}`).join(', ')
}

export default function ViolationRow({ violation, showCamera, cameraName, onAcknowledge, style }) {
  const missing = missingLabel(violation)
  const conf = violation.confidence != null ? `${(violation.confidence * 100).toFixed(0)}%` : '\u2014'

  return (
    <div
      style={style}
      className="flex items-center px-3.5 hover:bg-haven-surface-raised/50 transition-colors"
    >
      <span className="flex-[1.2] text-[13px] text-[#8b949e] overflow-hidden text-ellipsis whitespace-nowrap">
        {formatTime(violation.timestamp)}
      </span>
      {showCamera && (
        <span className="flex-[1.4] text-[13px] text-haven-text overflow-hidden text-ellipsis whitespace-nowrap">
          {cameraName || violation.camera_id || '\u2014'}
        </span>
      )}
      <span className="flex-[2] text-[13px] text-haven-danger font-medium overflow-hidden text-ellipsis whitespace-nowrap">
        {missing}
      </span>
      <span className="flex-[0.8] text-[13px] text-[#8b949e] overflow-hidden text-ellipsis whitespace-nowrap">
        {conf}
      </span>
      {onAcknowledge && (
        <span className="flex-[0.6] flex justify-end">
          {!violation.acknowledged && (
            <button
              onClick={(e) => { e.stopPropagation(); onAcknowledge(violation.id) }}
              className="text-[11px] px-2 py-0.5 rounded bg-haven-accent/15 text-haven-accent hover:bg-haven-accent/25 transition-colors border-none cursor-pointer"
            >
              Ack
            </button>
          )}
        </span>
      )}
    </div>
  )
}
