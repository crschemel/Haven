import { useState } from 'react'
import { useToast } from '../../context/ToastContext'

export default function GeneralSettings() {
  const { addToast } = useToast()
  const [orgName, setOrgName] = useState('')
  const [apiEnabled, setApiEnabled] = useState(false)
  const [apiPort, setApiPort] = useState('19876')
  const [saving, setSaving] = useState(false)

  async function handleSaveOrg() {
    if (!orgName.trim()) return
    setSaving(true)
    try {
      // TODO: wire to backend when org settings API is available
      addToast('Organization name updated', 'success')
    } catch (e) {
      addToast('Failed to save', 'danger')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex flex-col gap-6 max-w-lg">
      <h2 className="text-haven-text text-lg font-semibold m-0">General</h2>

      {/* Org name */}
      <div className="bg-haven-surface border border-haven-border rounded-lg p-4 flex flex-col gap-3">
        <h3 className="text-haven-text text-sm font-semibold m-0">Organization Name</h3>
        <div className="flex gap-2">
          <input
            className="flex-1 bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2 outline-none focus:border-haven-accent transition-colors"
            value={orgName}
            onChange={e => setOrgName(e.target.value)}
            placeholder="Enter organization name"
          />
          <button
            className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors disabled:opacity-50"
            onClick={handleSaveOrg}
            disabled={saving || !orgName.trim()}
          >
            Save
          </button>
        </div>
      </div>

      {/* API Server */}
      <div className="bg-haven-surface border border-haven-border rounded-lg p-4 flex flex-col gap-3">
        <h3 className="text-haven-text text-sm font-semibold m-0">API Server</h3>
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={apiEnabled}
            onChange={e => setApiEnabled(e.target.checked)}
            className="accent-haven-accent w-4 h-4"
          />
          <span className="text-sm text-haven-text">Enable local API server</span>
        </label>
        {apiEnabled && (
          <div className="flex flex-col gap-1">
            <label className="text-haven-text-muted text-xs font-medium">Port</label>
            <input
              className="w-32 bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2 outline-none focus:border-haven-accent transition-colors"
              value={apiPort}
              onChange={e => setApiPort(e.target.value)}
            />
          </div>
        )}
      </div>

      {/* About */}
      <div className="bg-haven-surface border border-haven-border rounded-lg p-4 flex flex-col gap-2">
        <h3 className="text-haven-text text-sm font-semibold m-0">About</h3>
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-lg bg-haven-accent/15 flex items-center justify-center">
            <span className="text-haven-accent font-bold text-lg tracking-[2px]">H</span>
          </div>
          <div>
            <p className="text-haven-text text-sm font-semibold m-0">Haven v0.2.0</p>
            <p className="text-haven-text-muted text-xs m-0">by DeltaQ</p>
          </div>
        </div>
      </div>
    </div>
  )
}
