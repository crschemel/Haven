export default function SidebarHeader({ collapsed, onToggle }) {
  return (
    <div className={`flex items-center mb-6 ${collapsed ? 'justify-center' : 'justify-between'}`}>
      {!collapsed && (
        <span className="text-haven-accent font-bold text-xl tracking-[4px]">HAVEN</span>
      )}
      <button
        onClick={onToggle}
        className="text-haven-text-muted hover:text-haven-text transition-colors p-1"
        title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>
    </div>
  )
}
