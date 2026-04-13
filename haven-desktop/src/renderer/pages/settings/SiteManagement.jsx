import { useState } from 'react'
import { useSites } from '../../hooks/useSites'
import { useCameras } from '../../hooks/useCameras'
import { useToast } from '../../context/ToastContext'
import DataTable from '../../components/ui/DataTable'
import SiteFormModal from '../../components/sites/SiteFormModal'
import ConfirmDialog from '../../components/ui/ConfirmDialog'

export default function SiteManagement() {
  const { sites, refresh } = useSites()
  const { cameras } = useCameras()
  const { addToast } = useToast()
  const [showForm, setShowForm] = useState(false)
  const [editSite, setEditSite] = useState(null)
  const [deleteSite, setDeleteSite] = useState(null)

  function cameraCount(siteId) {
    return cameras.filter(c => c.site_id === siteId).length
  }

  async function handleCreate(data) {
    await window.haven.sites.create(data)
    addToast('Site connected', 'success')
    refresh()
  }

  async function handleUpdate(data) {
    await window.haven.sites.update(editSite.id, data)
    addToast('Site updated', 'success')
    setEditSite(null)
    refresh()
  }

  async function handleDelete() {
    await window.haven.sites.delete(deleteSite.id)
    addToast('Site deleted', 'success')
    setDeleteSite(null)
    refresh()
  }

  const columns = [
    { key: 'name', label: 'Name' },
    { key: 'address', label: 'Address' },
    { key: 'cameras', label: 'Cameras', sortable: false, render: (_, row) => cameraCount(row.id) },
    { key: 'createdAt', label: 'Created', render: (v) => v ? new Date(v).toLocaleDateString() : '\u2014' },
    {
      key: 'actions',
      label: '',
      sortable: false,
      render: (_, row) => (
        <div className="flex gap-2 justify-end">
          <button className="text-xs text-haven-text-muted hover:text-haven-text bg-transparent border-none cursor-pointer transition-colors" onClick={() => setEditSite(row)}>Edit</button>
          <button className="text-xs text-haven-danger hover:text-red-400 bg-transparent border-none cursor-pointer transition-colors" onClick={() => setDeleteSite(row)}>Delete</button>
        </div>
      ),
    },
  ]

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-haven-text text-lg font-semibold m-0">Sites</h2>
        <button
          className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors"
          onClick={() => setShowForm(true)}
        >
          Connect Site
        </button>
      </div>

      <DataTable columns={columns} data={sites} emptyTitle="No sites" emptyDescription="Connect your first site to get started." />

      {showForm && <SiteFormModal onClose={() => setShowForm(false)} onSave={handleCreate} />}
      {editSite && <SiteFormModal site={editSite} onClose={() => setEditSite(null)} onSave={handleUpdate} />}
      {deleteSite && (
        <ConfirmDialog
          title="Delete Site"
          message={`Are you sure you want to delete "${deleteSite.name}"? This will also remove all cameras and alert rules associated with this site.`}
          confirmLabel="Delete"
          danger
          onConfirm={handleDelete}
          onCancel={() => setDeleteSite(null)}
        />
      )}
    </div>
  )
}
