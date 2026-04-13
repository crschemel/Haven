import { useApp } from '../context/AppContext'

export default function DevPanel() {
  const { piList, violations, onlineCount, todayViolations, devMode, setDevMode } = useApp()

  if (!devMode) return null

  return (
    <div className="fixed bottom-4 right-4 w-[340px] max-h-[60vh] overflow-y-auto bg-haven-bg/95 border border-haven-accent rounded-lg z-[200] text-xs font-mono">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-haven-border sticky top-0 bg-haven-bg/[0.98]">
        <span className="text-haven-accent font-bold text-xs tracking-[2px]">DEV PANEL</span>
        <button
          className="bg-transparent border-none text-haven-text-muted hover:text-haven-text cursor-pointer text-base leading-none p-0 transition-colors"
          onClick={() => setDevMode(false)}
        >
          &times;
        </button>
      </div>

      {/* State Summary */}
      <section className="px-3 py-2.5 border-b border-haven-surface-raised">
        <div className="text-haven-accent text-[10px] font-bold tracking-wide mb-1.5">State Summary</div>
        <Row label="Total Cameras" value={piList.length} />
        <Row label="Online" value={onlineCount} />
        <Row label="Violations (buffer)" value={violations.length} />
        <Row label="Today's Violations" value={todayViolations.length} />
      </section>

      {/* Pi List */}
      <section className="px-3 py-2.5 border-b border-haven-surface-raised">
        <div className="text-haven-accent text-[10px] font-bold tracking-wide mb-1.5">Pi List</div>
        {piList.map(pi => (
          <div key={pi.id} className="flex gap-2 items-center py-0.5">
            <span className="text-haven-text text-xs flex-1">{pi.name}</span>
            <span className={`text-[11px] ${pi.status === 'online' ? 'text-haven-success' : 'text-haven-text-muted'}`}>
              {pi.status}
            </span>
            <span className="text-haven-text-muted text-[11px]">{pi.ip}:{pi.port}</span>
          </div>
        ))}
        {piList.length === 0 && <span className="text-gray-600 text-[11px]">No cameras added.</span>}
      </section>

      {/* Last 5 Violations */}
      <section className="px-3 py-2.5 border-b border-haven-surface-raised">
        <div className="text-haven-accent text-[10px] font-bold tracking-wide mb-1.5">Last 5 Violations</div>
        {violations.slice(-5).reverse().map((v, i) => (
          <div key={i} className="text-gray-600 text-[11px] break-all">{JSON.stringify(v)}</div>
        ))}
        {violations.length === 0 && <span className="text-gray-600 text-[11px]">None.</span>}
      </section>
    </div>
  )
}

function Row({ label, value }) {
  return (
    <div className="flex justify-between py-0.5">
      <span className="text-[#8b949e] text-xs">{label}</span>
      <span className="text-haven-text text-xs font-semibold">{value}</span>
    </div>
  )
}
