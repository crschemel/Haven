import { useState } from 'react'
import Modal from '../ui/Modal'
import AlertChannelConfig from './AlertChannelConfig'
import { useSites } from '../../hooks/useSites'
import Spinner from '../ui/Spinner'

const PPE_CLASSES = ['Hardhat', 'Vest', 'Gloves', 'Goggles', 'Boots']
const CHANNELS = ['email', 'sms', 'webhook', 'file']

export default function AlertRuleFormModal({ rule = null, onClose, onSave }) {
  const isEdit = !!rule
  const { sites } = useSites()
  const [name, setName] = useState(rule?.name || '')
  const [siteId, setSiteId] = useState(rule?.siteId || sites[0]?.id || '')
  const [channel, setChannel] = useState(rule?.channel || 'email')
  const [config, setConfig] = useState(rule?.config || {})
  const [ppeClasses, setPpeClasses] = useState(new Set(rule?.ppeClasses || []))
  const [enabled, setEnabled] = useState(rule?.enabled !== false)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [error, setError] = useState('')

  function togglePpe(cls) {
    setPpeClasses(prev => {
      const next = new Set(prev)
      if (next.has(cls)) next.delete(cls)
      else next.add(cls)
      return next
    })
  }

  async function handleSave() {
    if (!name.trim()) { setError('Rule name is required.'); return }
    if (!siteId) { setError('Please select a site.'); return }
    setSaving(true)
    setError('')
    try {
      await onSave({
        name: name.trim(),
        siteId,
        channel,
        config,
        ppeClasses: ppeClasses.size > 0 ? [...ppeClasses] : null,
        enabled,
      })
      onClose()
    } catch (e) {
      setError(e?.message || 'Failed to save rule.')
    } finally {
      setSaving(false)
    }
  }

  async function handleTest() {
    if (!rule?.id) return
    setTesting(true)
    try {
      await window.haven.alertRules.test(rule.id)
    } catch (e) {
      setError('Test failed: ' + (e?.message || 'Unknown error'))
    } finally {
      setTesting(false)
    }
  }

  return (
    <Modal title={isEdit ? 'Edit Alert Rule' : 'Add Alert Rule'} onClose={onClose} width="w-[520px]">
      <div className="px-5 py-4 flex flex-col gap-4">
        {/* Site dropdown */}
        <FieldGroup label="Site">
          <select
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none"
            value={siteId}
            onChange={e => setSiteId(e.target.value)}
          >
            <option value="">Select a site...</option>
            {sites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </FieldGroup>

        {/* Rule name */}
        <FieldGroup label="Rule Name">
          <input
            className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors"
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder="e.g. Missing Hardhat Alert"
          />
        </FieldGroup>

        {/* Channel selector */}
        <FieldGroup label="Channel">
          <div className="flex gap-2">
            {CHANNELS.map(ch => (
              <label key={ch} className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md border cursor-pointer text-sm transition-colors ${channel === ch ? 'bg-haven-accent/15 border-haven-accent/40 text-haven-accent' : 'border-haven-border text-haven-text-muted hover:text-haven-text'}`}>
                <input
                  type="radio"
                  name="channel"
                  value={ch}
                  checked={channel === ch}
                  onChange={() => { setChannel(ch); setConfig({}) }}
                  className="hidden"
                />
                {ch.charAt(0).toUpperCase() + ch.slice(1)}
              </label>
            ))}
          </div>
        </FieldGroup>

        {/* Channel config */}
        <AlertChannelConfig channel={channel} config={config} onChange={setConfig} />

        {/* PPE classes */}
        <FieldGroup label="PPE Classes (leave empty for all)">
          <div className="flex flex-wrap gap-2">
            {PPE_CLASSES.map(cls => (
              <label key={cls} className="flex items-center gap-1.5 text-sm text-haven-text-muted cursor-pointer hover:text-haven-text transition-colors">
                <input
                  type="checkbox"
                  checked={ppeClasses.has(cls)}
                  onChange={() => togglePpe(cls)}
                  className="accent-haven-accent w-3.5 h-3.5"
                />
                {cls}
              </label>
            ))}
          </div>
        </FieldGroup>

        {/* Enable toggle */}
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={enabled}
            onChange={e => setEnabled(e.target.checked)}
            className="accent-haven-accent w-4 h-4"
          />
          <span className="text-sm text-haven-text">Enabled</span>
        </label>

        {error && <p className="text-haven-danger text-xs m-0">{error}</p>}
      </div>

      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        {isEdit && (
          <button
            className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors disabled:opacity-50 mr-auto"
            onClick={handleTest}
            disabled={testing}
          >
            {testing ? <Spinner size="sm" /> : 'Test'}
          </button>
        )}
        <button
          className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors"
          onClick={onClose}
        >
          Cancel
        </button>
        <button
          className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={handleSave}
          disabled={saving}
        >
          {saving ? 'Saving...' : isEdit ? 'Update' : 'Create Rule'}
        </button>
      </div>
    </Modal>
  )
}

function FieldGroup({ label, children }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label className="text-[#8b949e] text-xs font-medium">{label}</label>
      {children}
    </div>
  )
}
