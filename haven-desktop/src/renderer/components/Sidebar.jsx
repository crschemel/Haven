import { useState } from 'react'
import { useApp } from '../context/AppContext'
import AddPiModal from './AddPiModal'

const statusColor = {
  online: 'bg-haven-success',
  offline: 'bg-haven-text-muted',
  unknown: 'bg-yellow-500',
}

export default function Sidebar() {
  const { piList, removePi, selectedPiId, setSelectedPiId } = useApp()
  const [showAdd, setShowAdd] = useState(false)
  const [collapsed, setCollapsed] = useState(false)

  return (
    <aside
      className={`
        bg-haven-surface flex flex-col border-r border-haven-border
        transition-all duration-300 ease-in-out
        ${collapsed ? 'w-14 min-w-[56px] px-2 py-5' : 'w-[200px] min-w-[200px] px-3 py-5'}
      `}
    >
      {/* Logo + hamburger */}
      <div className={`flex items-center mb-6 ${collapsed ? 'justify-center' : 'justify-between'}`}>
        {!collapsed && (
          <span className="text-haven-accent font-bold text-xl tracking-[4px]">HAVEN</span>
        )}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="text-haven-text-muted hover:text-haven-text transition-colors p-1"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
      </div>

      {/* Pi list */}
      <div className="flex-1 overflow-y-auto">
        {piList.length === 0 && !collapsed && (
          <p className="text-haven-text-muted text-[13px]">No cameras added yet.</p>
        )}
        {piList.map(pi => {
          const isSelected = selectedPiId === pi.id
          return (
            <div
              key={pi.id}
              onClick={() => setSelectedPiId(pi.id)}
              className={`
                flex items-center gap-2 rounded-md mb-1 cursor-pointer
                transition-colors duration-150
                ${collapsed ? 'justify-center p-2' : 'px-2 py-1.5'}
                ${isSelected
                  ? 'bg-haven-accent/15 border border-haven-accent/30'
                  : 'hover:bg-haven-surface-raised border border-transparent'
                }
              `}
              title={collapsed ? pi.name : undefined}
            >
              <span className={`w-2 h-2 rounded-full flex-shrink-0 ${statusColor[pi.status] || statusColor.unknown}`} />
              {!collapsed && (
                <>
                  <span className="flex-1 text-sm text-haven-text overflow-hidden text-ellipsis whitespace-nowrap">
                    {pi.name}
                  </span>
                  <button
                    className="bg-transparent border-none text-haven-text-muted hover:text-haven-danger cursor-pointer text-base leading-none p-0 transition-colors"
                    onClick={(e) => { e.stopPropagation(); removePi(pi.id) }}
                    title="Remove"
                  >
                    &times;
                  </button>
                </>
              )}
            </div>
          )
        })}
      </div>

      {/* Add button */}
      <button
        className={`
          mt-3 bg-haven-accent text-white border-none rounded-md
          font-semibold text-[13px] cursor-pointer
          hover:bg-orange-600 active:bg-orange-700 transition-colors
          ${collapsed ? 'p-2 text-lg' : 'py-2 px-3'}
        `}
        onClick={() => setShowAdd(true)}
        title={collapsed ? 'Add Camera' : undefined}
      >
        {collapsed ? '+' : '+ Add Camera'}
      </button>

      {showAdd && <AddPiModal onClose={() => setShowAdd(false)} />}
    </aside>
  )
}
