import { useState } from 'react'
import Modal from '../ui/Modal'

export default function ApiKeyCreateModal({ onClose, onCreate }) {
  const [name, setName] = useState('')
  const [permissions, setPermissions] = useState({ read: true, write: false })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [createdKey, setCreatedKey] = useState(null)
  const [copied, setCopied] = useState(false)

  async function handleCreate() {
    if (!name.trim()) { setError('Name is required.'); return }
    setSaving(true)
    setError('')
    try {
      const result = await onCreate({ name: name.trim(), permissions })
      setCreatedKey(result.key || result.apiKey || result)
    } catch (e) {
      setError(e?.message || 'Failed to create API key.')
    } finally {
      setSaving(false)
    }
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(createdKey)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {}
  }

  if (createdKey) {
    return (
      <Modal title="API Key Created" onClose={onClose}>
        <div className="px-5 py-4 flex flex-col gap-3">
          <div className="bg-haven-danger/10 border border-haven-danger/30 rounded-md p-3">
            <p className="text-haven-danger text-sm font-semibold m-0 mb-1">This key will not be shown again.</p>
            <p className="text-haven-text-muted text-xs m-0">Copy it now and store it securely.</p>
          </div>
          <div className="flex gap-2">
            <code className="flex-1 bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2 break-all select-all">
              {createdKey}
            </code>
            <button
              className="border-none rounded-md px-3 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors flex-shrink-0"
              onClick={handleCopy}
            >
              {copied ? 'Copied!' : 'Copy'}
            </button>
          </div>
        </div>
        <div className="flex justify-end px-5 py-3 border-t border-haven-border">
          <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors" onClick={onClose}>
            Done
          </button>
        </div>
      </Modal>
    )
  }

  return (
    <Modal title="Create API Key" onClose={onClose}>
      <div className="px-5 py-4 flex flex-col gap-3">
        <FieldGroup label="Key Name">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder="e.g. CI/CD Pipeline"
            autoFocus
          />
        </FieldGroup>
        <FieldGroup label="Permissions">
          <div className="flex gap-4">
            <label className="flex items-center gap-2 text-sm text-haven-text cursor-pointer">
              <input type="checkbox" checked={permissions.read} onChange={e => setPermissions(p => ({ ...p, read: e.target.checked }))} className="accent-haven-accent w-3.5 h-3.5" />
              Read
            </label>
            <label className="flex items-center gap-2 text-sm text-haven-text cursor-pointer">
              <input type="checkbox" checked={permissions.write} onChange={e => setPermissions(p => ({ ...p, write: e.target.checked }))} className="accent-haven-accent w-3.5 h-3.5" />
              Write
            </label>
          </div>
        </FieldGroup>
        {error && <p className="text-haven-danger text-xs m-0">{error}</p>}
      </div>
      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors" onClick={onClose}>Cancel</button>
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50" onClick={handleCreate} disabled={saving}>
          {saving ? 'Creating...' : 'Create Key'}
        </button>
      </div>
    </Modal>
  )
}

function FieldGroup({ label, children }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-[#8b949e] text-xs font-medium">{label}</label>
      {children}
    </div>
  )
}
