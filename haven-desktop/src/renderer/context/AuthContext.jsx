import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [token, setToken] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    let cancelled = false
    async function checkSession() {
      try {
        const session = await window.haven.auth.getSession()
        if (!cancelled && session?.user) {
          setUser(session.user)
          setToken(session.token || null)
        }
      } catch (err) {
        console.error('Failed to check session:', err)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    checkSession()
    return () => { cancelled = true }
  }, [])

  const login = useCallback(async (email, password) => {
    const result = await window.haven.auth.login(email, password)
    if (result.error) {
      throw new Error(result.error)
    }
    setUser(result.user)
    setToken(result.token)
    return result
  }, [])

  const logout = useCallback(async () => {
    try {
      await window.haven.auth.logout()
    } catch (err) {
      console.error('Logout error:', err)
    }
    setUser(null)
    setToken(null)
    navigate('/login')
  }, [navigate])

  const isAuthenticated = !!user
  const isAdmin = user?.role === 'admin'

  return (
    <AuthContext.Provider value={{ user, token, loading, isAuthenticated, isAdmin, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
