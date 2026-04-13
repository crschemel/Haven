export default function StatCard({ label, value, icon: Icon, accent, accentBg }) {
  return (
    <div className={`${accentBg || 'bg-haven-surface'} border border-haven-border rounded-lg px-5 py-3 flex items-center gap-3 min-w-[120px] transition-colors duration-150`}>
      {Icon && (
        <div className={`${accent || 'text-haven-text-muted'} opacity-60`}>
          <Icon />
        </div>
      )}
      <div className="flex flex-col">
        <span className={`text-[28px] font-bold leading-none ${accent || 'text-haven-text'}`}>
          {value}
        </span>
        <span className="text-haven-text-muted text-[11px] mt-1 uppercase tracking-wide">
          {label}
        </span>
      </div>
    </div>
  )
}
