import { useState, useEffect } from 'react'
import { useToast } from '../../context/ToastContext'
import DataTable from '../../components/ui/DataTable'
import ApiKeyCreateModal from '../../components/apikeys/ApiKeyCreateModal'
import ConfirmDialog from '../../components/ui/ConfirmDialog'
import Badge from '../../components/ui/Badge'

export default function ApiKeyManagement() {
  const { addToast } = useToast()
  const [keys, setKeys] = useState([])
  const [showCreate, setShowCreate] = useState(false)
  const [revokeKey, setRevokeKey] = useState(null)

  async function loadKeys() {
    try {
      const list = await window.haven.apiKeys.list()
      setKeys(list)
    } catch (err) {
      console.error('Failed to load API keys:', err)
    }
  }

  useEffect(() => { loadKeys() }, [])

  async function handleCreate(data) {
    const result = await window.haven.apiKeys.create(data)
    loadKeys()
    return result
  }

  async function handleRevoke() {
    await window.haven.apiKeys.revoke(revokeKey.id)
    addToast('API key revoked', 'success')
    setRevokeKey(null)
    loadKeys()
  }

  const columns = [
    { key: 'name', label: 'Name' },
    { key: 'prefix', label: 'Key', render: (v) => <code className="text-haven-text-muted text-xs">{v || '\u2014'}</code> },
    {
      key: 'permissions',
      label: 'Permissions',
      render: (v) => {
        if (!v) return '\u2014'
        return (
          <div className="flex gap-1">
            {v.read && <Badge variant="info">Read</Badge>}
            {v.write && <Badge variant="warning">Write</Badge>}
          </div>
        )
      },
    },
    { key: 'createdAt', label: 'Created', render: (v) => v ? new Date(v).toLocaleDateString() : '\u2014' },
    { key: 'lastUsed', label: 'Last Used', render: (v) => v ? new Date(v).toLocaleDateString() : 'Never' },
    {
      key: 'status',
      label: 'Status',
      render: (v) => <Badge variant={v === 'active' ? 'success' : 'danger'}>{v || 'active'}</Badge>,
    },
    {
      key: 'actions',
      label: '',
      sortable: false,
      render: (_, row) => (
        <div className="flex justify-end">
          {(row.status || 'active') === 'active' && (
            <button className="text-xs text-haven-danger hover:text-red-400 bg-transparent border-none cursor-pointer transition-colors" onClick={() => setRevokeKey(row)}>Revoke</button>
          )}
        </div>
      ),
    },
  ]

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-haven-text text-lg font-semibold m-0">API Keys</h2>
        <button
          className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors"
          onClick={() => setShowCreate(true)}
        >
          Create API Key
        </button>
      </div>

      <DataTable columns={columns} data={keys} emptyTitle="No API keys" emptyDescription="Create an API key to integrate with external services." />

      {showCreate && <ApiKeyCreateModal onClose={() => setShowCreate(false)} onCreate={handleCreate} />}
      {revokeKey && (
        <ConfirmDialog
          title="Revoke API Key"
          message={`Are you sure you want to revoke "${revokeKey.name}"? This action cannot be undone.`}
          confirmLabel="Revoke"
          danger
          onConfirm={handleRevoke}
          onCancel={() => setRevokeKey(null)}
        />
      )}
    </div>
  )
}
