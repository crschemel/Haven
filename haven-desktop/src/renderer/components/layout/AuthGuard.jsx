import { useEffect, useState } from 'react'
import { Outlet, Navigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import Spinner from '../ui/Spinner'

export default function AuthGuard() {
  const { isAuthenticated, loading } = useAuth()
  const [setupChecked, setSetupChecked] = useState(false)
  const [isSetup, setIsSetup] = useState(true)

  useEffect(() => {
    let cancelled = false
    async function check() {
      try {
        const result = await window.haven.auth.isSetup()
        if (!cancelled) setIsSetup(result)
      } catch {
        // If the API isn't available yet, assume setup is done
      } finally {
        if (!cancelled) setSetupChecked(true)
      }
    }
    check()
    return () => { cancelled = true }
  }, [])

  if (loading || !setupChecked) {
    return (
      <div className="h-screen flex items-center justify-center bg-haven-bg">
        <div className="flex flex-col items-center gap-3">
          <Spinner size="lg" className="text-haven-accent" />
          <span className="text-haven-text-muted text-sm">Loading...</span>
        </div>
      </div>
    )
  }

  if (!isSetup) {
    return <Navigate to="/setup" replace />
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}
