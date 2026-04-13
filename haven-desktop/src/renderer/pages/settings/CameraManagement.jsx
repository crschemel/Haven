import { useState, useMemo } from 'react'
import { useSites } from '../../hooks/useSites'
import { useCameras } from '../../hooks/useCameras'
import { useToast } from '../../context/ToastContext'
import { useApp } from '../../context/AppContext'
import DataTable from '../../components/ui/DataTable'
import Modal from '../../components/ui/Modal'
import ConfirmDialog from '../../components/ui/ConfirmDialog'
import StatusBadge from '../../components/ui/StatusBadge'
import Spinner from '../../components/ui/Spinner'

export default function CameraManagement() {
  const { sites } = useSites()
  const { cameras } = useCameras()
  const { refreshCameras } = useApp()
  const { addToast } = useToast()
  const [showForm, setShowForm] = useState(false)
  const [deleteCamera, setDeleteCamera] = useState(null)

  const siteMap = useMemo(() => Object.fromEntries(sites.map(s => [s.id, s.name])), [sites])

  async function handleDelete() {
    await window.haven.cameras.delete(deleteCamera.id)
    addToast('Camera deleted', 'success')
    setDeleteCamera(null)
    refreshCameras()
  }

  const columns = [
    { key: 'name', label: 'Name' },
    { key: 'site_id', label: 'Site', render: (v) => siteMap[v] || '\u2014' },
    { key: 'ip', label: 'IP' },
    { key: 'port', label: 'Port' },
    { key: 'status', label: 'Status', render: (v) => <StatusBadge status={v} /> },
    {
      key: 'actions',
      label: '',
      sortable: false,
      render: (_, row) => (
        <div className="flex gap-2 justify-end">
          <button className="text-xs text-haven-danger hover:text-red-400 bg-transparent border-none cursor-pointer transition-colors" onClick={() => setDeleteCamera(row)}>Delete</button>
        </div>
      ),
    },
  ]

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-haven-text text-lg font-semibold m-0">Cameras</h2>
        <button
          className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors"
          onClick={() => setShowForm(true)}
        >
          Add Camera
        </button>
      </div>

      <DataTable columns={columns} data={cameras} emptyTitle="No cameras" emptyDescription="Add a camera to start monitoring." />

      {showForm && <AddCameraModal sites={sites} onClose={() => setShowForm(false)} onSuccess={() => { setShowForm(false); refreshCameras() }} />}
      {deleteCamera && (
        <ConfirmDialog
          title="Delete Camera"
          message={`Are you sure you want to delete "${deleteCamera.name}"?`}
          confirmLabel="Delete"
          danger
          onConfirm={handleDelete}
          onCancel={() => setDeleteCamera(null)}
        />
      )}
    </div>
  )
}

function AddCameraModal({ sites, onClose, onSuccess }) {
  const { addToast } = useToast()
  const [name, setName] = useState('')
  const [siteId, setSiteId] = useState(sites[0]?.id || '')
  const [ip, setIp] = useState('')
  const [port, setPort] = useState('8765')
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState(null)
  const [error, setError] = useState('')

  async function handleTest() {
    setTesting(true)
    setTestResult(null)
    try {
      const result = await window.haven.cameras.test(ip.trim(), parseInt(port))
      setTestResult(result?.success ? 'ok' : 'fail')
      if (!result?.success) setError('Could not reach camera at that address.')
    } catch {
      setTestResult('fail')
      setError('Connection test failed.')
    } finally {
      setTesting(false)
    }
  }

  async function handleSave() {
    if (!name.trim()) { setError('Name is required.'); return }
    if (!ip.trim()) { setError('IP is required.'); return }
    if (!siteId) { setError('Select a site.'); return }
    setSaving(true)
    setError('')
    try {
      await window.haven.cameras.create({ name: name.trim(), siteId, ip: ip.trim(), port: parseInt(port) || 8765 })
      addToast('Camera added', 'success')
      onSuccess()
    } catch (e) {
      setError(e?.message || 'Failed to add camera.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title="Add Camera" onClose={onClose}>
      <div className="px-5 py-4 flex flex-col gap-3">
        <FieldGroup label="Camera Name">
          <input className={inputClass} value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Haven Camera 01" autoFocus />
        </FieldGroup>
        <FieldGroup label="Site">
          <select className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none" value={siteId} onChange={e => setSiteId(e.target.value)}>
            <option value="">Select a site...</option>
            {sites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </FieldGroup>
        <FieldGroup label="IP Address">
          <input className={inputClass} value={ip} onChange={e => setIp(e.target.value)} placeholder="e.g. 192.168.1.50" />
        </FieldGroup>
        <FieldGroup label="Port">
          <input className={inputClass} value={port} onChange={e => setPort(e.target.value)} placeholder="8765" />
        </FieldGroup>
        {error && <p className="text-haven-danger text-xs m-0">{error}</p>}
        {testResult === 'ok' && <p className="text-haven-success text-xs m-0">Connection successful!</p>}
      </div>
      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors disabled:opacity-50" onClick={handleTest} disabled={testing || !ip.trim()}>
          {testing ? <Spinner size="sm" /> : 'Test Connection'}
        </button>
        <button className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50" onClick={handleSave} disabled={saving}>
          {saving ? 'Adding...' : 'Add Camera'}
        </button>
      </div>
    </Modal>
  )
}

const inputClass = 'w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors'

function FieldGroup({ label, children }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-[#8b949e] text-xs font-medium">{label}</label>
      {children}
    </div>
  )
}
