const CONFIG = {
  online:  { label: 'Online',  dotClass: 'bg-haven-success animate-pulse-online', textClass: 'text-haven-success', bgClass: 'bg-haven-success/10' },
  offline: { label: 'Offline', dotClass: 'bg-haven-text-muted', textClass: 'text-haven-text-muted', bgClass: 'bg-haven-text-muted/10' },
  unknown: { label: 'Unknown', dotClass: 'bg-yellow-500', textClass: 'text-yellow-500', bgClass: 'bg-yellow-500/10' },
}

export default function StatusBadge({ status }) {
  const cfg = CONFIG[status] || CONFIG.unknown
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-xl text-xs font-semibold ${cfg.bgClass} ${cfg.textClass}`}>
      <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${cfg.dotClass}`} />
      {cfg.label}
    </span>
  )
}
