import { useState, useEffect, useMemo } from 'react'
import { useSites } from '../../hooks/useSites'
import { useToast } from '../../context/ToastContext'
import AlertRuleFormModal from '../../components/alerts/AlertRuleFormModal'
import ConfirmDialog from '../../components/ui/ConfirmDialog'
import Badge from '../../components/ui/Badge'

export default function AlertRuleManagement() {
  const { sites } = useSites()
  const { addToast } = useToast()
  const [rules, setRules] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [editRule, setEditRule] = useState(null)
  const [deleteRule, setDeleteRule] = useState(null)
  const [expandedSites, setExpandedSites] = useState(new Set())

  async function loadRules() {
    try {
      const list = await window.haven.alertRules.list()
      setRules(list)
    } catch (err) {
      console.error('Failed to load alert rules:', err)
    }
  }

  useEffect(() => { loadRules() }, [])

  const rulesBySite = useMemo(() => {
    const map = {}
    rules.forEach(r => {
      const sid = r.siteId || 'unassigned'
      if (!map[sid]) map[sid] = []
      map[sid].push(r)
    })
    return map
  }, [rules])

  const siteMap = useMemo(() => Object.fromEntries(sites.map(s => [s.id, s.name])), [sites])

  function toggleSite(siteId) {
    setExpandedSites(prev => {
      const next = new Set(prev)
      if (next.has(siteId)) next.delete(siteId)
      else next.add(siteId)
      return next
    })
  }

  async function handleCreate(data) {
    await window.haven.alertRules.create(data)
    addToast('Alert rule created', 'success')
    loadRules()
  }

  async function handleUpdate(data) {
    await window.haven.alertRules.update(editRule.id, data)
    addToast('Alert rule updated', 'success')
    setEditRule(null)
    loadRules()
  }

  async function handleDelete() {
    await window.haven.alertRules.delete(deleteRule.id)
    addToast('Alert rule deleted', 'success')
    setDeleteRule(null)
    loadRules()
  }

  async function handleToggle(rule) {
    await window.haven.alertRules.update(rule.id, { ...rule, enabled: !rule.enabled })
    loadRules()
  }

  const channelIcon = {
    email: '\u2709',
    sms: '\u{1F4F1}',
    webhook: '\u{1F517}',
    file: '\u{1F4C4}',
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-haven-text text-lg font-semibold m-0">Alert Rules</h2>
        <button
          className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors"
          onClick={() => setShowForm(true)}
        >
          Add Alert Rule
        </button>
      </div>

      {Object.keys(rulesBySite).length === 0 && (
        <div className="text-haven-text-muted text-sm py-8 text-center">No alert rules configured.</div>
      )}

      {Object.entries(rulesBySite).map(([siteId, siteRules]) => {
        const expanded = expandedSites.has(siteId)
        return (
          <div key={siteId} className="bg-haven-surface border border-haven-border rounded-lg overflow-hidden">
            <button
              className="w-full flex items-center justify-between px-4 py-3 bg-haven-bg/50 hover:bg-haven-surface-raised transition-colors border-none cursor-pointer text-left"
              onClick={() => toggleSite(siteId)}
            >
              <span className="text-haven-text font-semibold text-sm">{siteMap[siteId] || 'Unassigned'}</span>
              <div className="flex items-center gap-2">
                <Badge variant="neutral">{siteRules.length} rule{siteRules.length !== 1 ? 's' : ''}</Badge>
                <svg className={`w-4 h-4 text-haven-text-muted transition-transform ${expanded ? 'rotate-90' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
                </svg>
              </div>
            </button>
            {expanded && (
              <div className="divide-y divide-haven-border">
                {siteRules.map(rule => (
                  <div key={rule.id} className="flex items-center gap-3 px-4 py-2.5 hover:bg-haven-bg/30 transition-colors">
                    <span className="text-base" title={rule.channel}>{channelIcon[rule.channel] || '\u2022'}</span>
                    <span className="flex-1 text-sm text-haven-text">{rule.name}</span>
                    {rule.ppeClasses && (
                      <div className="flex gap-1">
                        {rule.ppeClasses.map(cls => <Badge key={cls} variant="info">{cls}</Badge>)}
                      </div>
                    )}
                    <label className="flex items-center cursor-pointer" title={rule.enabled ? 'Enabled' : 'Disabled'}>
                      <input
                        type="checkbox"
                        checked={rule.enabled !== false}
                        onChange={() => handleToggle(rule)}
                        className="accent-haven-accent w-4 h-4"
                      />
                    </label>
                    <button className="text-xs text-haven-text-muted hover:text-haven-text bg-transparent border-none cursor-pointer" onClick={() => setEditRule(rule)}>Edit</button>
                    <button className="text-xs text-haven-danger hover:text-red-400 bg-transparent border-none cursor-pointer" onClick={() => setDeleteRule(rule)}>Delete</button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      })}

      {showForm && <AlertRuleFormModal onClose={() => setShowForm(false)} onSave={handleCreate} />}
      {editRule && <AlertRuleFormModal rule={editRule} onClose={() => setEditRule(null)} onSave={handleUpdate} />}
      {deleteRule && (
        <ConfirmDialog
          title="Delete Alert Rule"
          message={`Are you sure you want to delete "${deleteRule.name}"?`}
          confirmLabel="Delete"
          danger
          onConfirm={handleDelete}
          onCancel={() => setDeleteRule(null)}
        />
      )}
    </div>
  )
}
