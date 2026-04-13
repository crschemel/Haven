import { Outlet, Navigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useEffect, useRef } from 'react'

export default function AdminGuard() {
  const { isAdmin } = useAuth()
  const { addToast } = useToast()
  const toasted = useRef(false)

  useEffect(() => {
    if (!isAdmin && !toasted.current) {
      toasted.current = true
      addToast('Access denied', 'danger')
    }
  }, [isAdmin, addToast])

  if (!isAdmin) {
    return <Navigate to="/sites" replace />
  }

  return <Outlet />
}
