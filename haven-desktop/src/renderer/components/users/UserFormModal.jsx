import { useState } from 'react'
import Modal from '../ui/Modal'

export default function UserFormModal({ user = null, onClose, onSave }) {
  const isEdit = !!user
  const [displayName, setDisplayName] = useState(user?.displayName || '')
  const [email, setEmail] = useState(user?.email || '')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState(user?.role || 'operator')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSave() {
    if (!displayName.trim()) { setError('Name is required.'); return }
    if (!email.trim()) { setError('Email is required.'); return }
    if (!isEdit && !password) { setError('Password is required.'); return }
    setSaving(true)
    setError('')
    try {
      const data = { displayName: displayName.trim(), email: email.trim(), role }
      if (password) data.password = password
      await onSave(data)
      onClose()
    } catch (e) {
      setError(e?.message || 'Failed to save user.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title={isEdit ? 'Edit User' : 'Add User'} onClose={onClose}>
      <div className="px-5 py-4 flex flex-col gap-3">
        <FieldGroup label="Display Name">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={displayName}
            onChange={e => setDisplayName(e.target.value)}
            autoFocus
          />
        </FieldGroup>
        <FieldGroup label="Email">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={email}
            onChange={e => setEmail(e.target.value)}
            type="email"
          />
        </FieldGroup>
        <FieldGroup label={isEdit ? 'New Password (leave blank to keep)' : 'Password'}>
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={password}
            onChange={e => setPassword(e.target.value)}
            type="password"
          />
        </FieldGroup>
        <FieldGroup label="Role">
          <select
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none"
            value={role}
            onChange={e => setRole(e.target.value)}
          >
            <option value="admin">Admin</option>
            <option value="operator">Operator</option>
          </select>
        </FieldGroup>
        {error && <p className="text-haven-danger text-xs m-0">{error}</p>}
      </div>
      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors" onClick={onClose}>Cancel</button>
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50" onClick={handleSave} disabled={saving}>
          {saving ? 'Saving...' : isEdit ? 'Update' : 'Add User'}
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
