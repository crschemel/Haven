import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Spinner from '../components/ui/Spinner'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    if (!email.trim() || !password) return
    setLoading(true)
    setError('')
    try {
      await login(email.trim(), password)
      navigate('/sites')
    } catch (err) {
      setError(err?.message || 'Invalid email or password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="h-screen flex items-center justify-center bg-haven-bg font-[-apple-system,BlinkMacSystemFont,'Segoe_UI',sans-serif]">
      <div className="w-[380px] flex flex-col items-center">
        {/* Logo */}
        <div className="mb-8 text-center">
          <h1 className="text-haven-accent text-4xl font-bold tracking-[8px] m-0">HAVEN</h1>
          <p className="text-haven-text-muted text-sm mt-1 tracking-wider">by DeltaQ</p>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="w-full bg-haven-surface border border-haven-border rounded-[10px] p-6 flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <label className="text-haven-text-muted text-xs font-medium">Email</label>
            <input
              type="email"
              className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2.5 outline-none focus:border-haven-accent transition-colors"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="you@company.com"
              autoFocus
            />
          </div>

          <div className="flex flex-col gap-1">
            <label className="text-haven-text-muted text-xs font-medium">Password</label>
            <input
              type="password"
              className="w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2.5 outline-none focus:border-haven-accent transition-colors"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder="Enter password"
            />
          </div>

          {error && (
            <div className="bg-haven-danger/10 border border-haven-danger/30 rounded-md px-3 py-2">
              <p className="text-haven-danger text-sm m-0">{error}</p>
            </div>
          )}

          <button
            type="submit"
            className="w-full bg-haven-accent text-white border-none rounded-md py-2.5 font-semibold text-sm cursor-pointer hover:bg-orange-600 active:bg-orange-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            disabled={loading || !email.trim() || !password}
          >
            {loading && <Spinner size="sm" />}
            {loading ? 'Signing In...' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  )
}
