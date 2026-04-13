import { useState } from 'react'
import Spinner from '../ui/Spinner'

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

export default function ServiceControls({ cameraId }) {
  const [busy, setBusy] = useState(null)

  async function run(action) {
    setBusy(action)
    try {
      await window.haven.service.action(cameraId, action)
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
            {busy === action ? <Spinner size="sm" /> : null}
            {busy === action ? '' : action.charAt(0).toUpperCase() + action.slice(1)}
          </button>
        )
      })}
    </div>
  )
}
