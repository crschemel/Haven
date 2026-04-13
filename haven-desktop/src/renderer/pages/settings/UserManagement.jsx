import { useState, useEffect } from 'react'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import DataTable from '../../components/ui/DataTable'
import UserFormModal from '../../components/users/UserFormModal'
import ConfirmDialog from '../../components/ui/ConfirmDialog'
import Badge from '../../components/ui/Badge'

export default function UserManagement() {
  const { user: currentUser } = useAuth()
  const { addToast } = useToast()
  const [users, setUsers] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [editUser, setEditUser] = useState(null)
  const [deleteUser, setDeleteUser] = useState(null)

  async function loadUsers() {
    try {
      const list = await window.haven.users.list()
      setUsers(list)
    } catch (err) {
      console.error('Failed to load users:', err)
    }
  }

  useEffect(() => { loadUsers() }, [])

  async function handleCreate(data) {
    await window.haven.users.create(data)
    addToast('User created', 'success')
    setShowForm(false)
    loadUsers()
  }

  async function handleUpdate(data) {
    await window.haven.users.update(editUser.id, data)
    addToast('User updated', 'success')
    setEditUser(null)
    loadUsers()
  }

  async function handleDelete() {
    await window.haven.users.delete(deleteUser.id)
    addToast('User deleted', 'success')
    setDeleteUser(null)
    loadUsers()
  }

  const columns = [
    { key: 'displayName', label: 'Name' },
    { key: 'email', label: 'Email' },
    { key: 'role', label: 'Role', render: (v) => <Badge variant={v === 'admin' ? 'info' : 'neutral'}>{v}</Badge> },
    { key: 'lastLogin', label: 'Last Login', render: (v) => v ? new Date(v).toLocaleDateString() : 'Never' },
    {
      key: 'actions',
      label: '',
      sortable: false,
      render: (_, row) => (
        <div className="flex gap-2 justify-end">
          <button className="text-xs text-haven-text-muted hover:text-haven-text bg-transparent border-none cursor-pointer transition-colors" onClick={() => setEditUser(row)}>Edit</button>
          {row.id !== currentUser?.id && (
            <button className="text-xs text-haven-danger hover:text-red-400 bg-transparent border-none cursor-pointer transition-colors" onClick={() => setDeleteUser(row)}>Delete</button>
          )}
        </div>
      ),
    },
  ]

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-haven-text text-lg font-semibold m-0">Users</h2>
        <button
          className="bg-haven-accent text-white border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer hover:bg-orange-600 transition-colors"
          onClick={() => setShowForm(true)}
        >
          Add User
        </button>
      </div>

      <DataTable columns={columns} data={users} emptyTitle="No users" emptyDescription="Create a user to grant access." />

      {showForm && <UserFormModal onClose={() => setShowForm(false)} onSave={handleCreate} />}
      {editUser && <UserFormModal user={editUser} onClose={() => setEditUser(null)} onSave={handleUpdate} />}
      {deleteUser && (
        <ConfirmDialog
          title="Delete User"
          message={`Are you sure you want to delete "${deleteUser.displayName}"?`}
          confirmLabel="Delete"
          danger
          onConfirm={handleDelete}
          onCancel={() => setDeleteUser(null)}
        />
      )}
    </div>
  )
}
