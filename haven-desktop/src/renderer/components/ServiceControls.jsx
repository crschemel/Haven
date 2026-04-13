import { useState } from 'react'
import { useApp } from '../context/AppContext'

const actionConfig = {
  start: {
    base: 'bg-haven-success/15 text-haven-success hover:bg-haven-success/25 active:bg-haven-success/35',
  },
  stop: {
    base: 'bg-haven-danger/15 text-haven-danger hover:bg-haven-danger/25 active:bg-haven-danger/35',
  },
  restart: {
    base: 'bg-yellow-500/15 text-yellow-500 hover:bg-yellow-500/25 active:bg-yellow-500/35',
  },
}

function Spinner() {
  return (
    <svg className="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
    </svg>
  )
}

export default function ServiceControls({ piId }) {
  const { serviceAction } = useApp()
  const [busy, setBusy] = useState(null)

  async function run(action) {
    setBusy(action)
    try {
      await serviceAction(piId, action)
    } catch (e) {
      console.error('Service action failed:', e)
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="flex gap-1.5">
      {['start', 'stop', 'restart'].map(action => {
        const cfg = actionConfig[action]
        return (
          <button
            key={action}
            className={`
              border-none rounded-[5px] px-3 py-1.5 text-xs font-semibold
              cursor-pointer transition-colors duration-150
              disabled:opacity-50 disabled:cursor-not-allowed
              flex items-center gap-1.5
              ${cfg.base}
            `}
            disabled={!!busy}
            onClick={() => run(action)}
            title={`${action} haven-monitor`}
          >
            {busy === action ? <Spinner /> : null}
            {busy === action ? '' : action.charAt(0).toUpperCase() + action.slice(1)}
          </button>
        )
      })}
    </div>
  )
}
