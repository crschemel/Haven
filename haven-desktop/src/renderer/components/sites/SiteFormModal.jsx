import { useState } from 'react'
import Modal from '../ui/Modal'

export default function SiteFormModal({ site = null, onClose, onSave }) {
  const isEdit = !!site
  const [name, setName] = useState(site?.name || '')
  const [address, setAddress] = useState(site?.address || '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSave() {
    if (!name.trim()) {
      setError('Site name is required.')
      return
    }
    setSaving(true)
    setError('')
    try {
      await onSave({ name: name.trim(), address: address.trim() })
      onClose()
    } catch (e) {
      setError(e?.message || 'Failed to save site.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title={isEdit ? 'Edit Site' : 'Connect Site'} onClose={onClose}>
      <div className="px-5 py-4 flex flex-col gap-3">
        <FieldGroup label="Site Name">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder="e.g. Downtown Tower"
            autoFocus
          />
        </FieldGroup>
        <FieldGroup label="Address (optional)">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={address}
            onChange={e => setAddress(e.target.value)}
            placeholder="e.g. 123 Main St"
          />
        </FieldGroup>
        {error && <p className="text-haven-danger text-xs m-0">{error}</p>}
      </div>
      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        <button
          className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors"
          onClick={onClose}
        >
          Cancel
        </button>
        <button
          className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={handleSave}
          disabled={saving || !name.trim()}
        >
          {saving ? 'Saving...' : isEdit ? 'Update Site' : 'Connect Site'}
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
