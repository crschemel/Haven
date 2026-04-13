import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Spinner from '../components/ui/Spinner'

const STEPS = ['Organization', 'Admin Account', 'Connect Site']

export default function SetupWizard() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Step 1: Organization
  const [orgName, setOrgName] = useState('')

  // Step 2: Admin account
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  // Step 3: First site
  const [siteName, setSiteName] = useState('')
  const [siteAddress, setSiteAddress] = useState('')

  function canNext() {
    if (step === 0) return orgName.trim().length > 0
    if (step === 1) return displayName.trim() && email.trim() && password && password === confirmPassword
    if (step === 2) return true // site is optional in a way, but name is encouraged
    return false
  }

  async function handleComplete() {
    setLoading(true)
    setError('')
    try {
      await window.haven.auth.setup({
        orgName: orgName.trim(),
        admin: {
          displayName: displayName.trim(),
          email: email.trim(),
          password,
        },
        site: siteName.trim() ? {
          name: siteName.trim(),
          address: siteAddress.trim() || undefined,
        } : undefined,
      })
      navigate('/sites')
    } catch (e) {
      setError(e?.message || 'Setup failed.')
    } finally {
      setLoading(false)
    }
  }

  function handleNext() {
    if (step < 2) {
      setError('')
      setStep(step + 1)
    } else {
      handleComplete()
    }
  }

  function handleBack() {
    if (step > 0) {
      setError('')
      setStep(step - 1)
    }
  }

  return (
    <div className="h-screen flex items-center justify-center bg-haven-bg font-[-apple-system,BlinkMacSystemFont,'Segoe_UI',sans-serif]">
      <div className="w-[480px] flex flex-col items-center">
        {/* Logo */}
        <div className="mb-6 text-center">
          <h1 className="text-haven-accent text-3xl font-bold tracking-[6px] m-0">HAVEN</h1>
          <p className="text-haven-text-muted text-sm mt-1 tracking-wider">by DeltaQ</p>
        </div>

        {/* Step indicator */}
        <div className="flex items-center gap-2 mb-6 w-full justify-center">
          {STEPS.map((label, i) => (
            <div key={i} className="flex items-center gap-2">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-colors ${i <= step ? 'bg-haven-accent text-white' : 'bg-haven-surface-raised text-haven-text-muted border border-haven-border'}`}>
                {i + 1}
              </div>
              <span className={`text-xs ${i <= step ? 'text-haven-text' : 'text-haven-text-muted'} hidden sm:inline`}>{label}</span>
              {i < STEPS.length - 1 && (
                <div className={`w-8 h-px ${i < step ? 'bg-haven-accent' : 'bg-haven-border'}`} />
              )}
            </div>
          ))}
        </div>

        {/* Form card */}
        <div className="w-full bg-haven-surface border border-haven-border rounded-[10px] overflow-hidden">
          <div className="p-6 flex flex-col gap-4">
            {step === 0 && (
              <>
                <h2 className="text-haven-text text-lg font-semibold m-0">Name your organization</h2>
                <p className="text-haven-text-muted text-sm m-0">This will be displayed across Haven.</p>
                <FieldGroup label="Organization Name">
                  <input
                    className={inputClass}
                    value={orgName}
                    onChange={e => setOrgName(e.target.value)}
                    placeholder="e.g. Acme Construction"
                    autoFocus
                  />
                </FieldGroup>
              </>
            )}

            {step === 1 && (
              <>
                <h2 className="text-haven-text text-lg font-semibold m-0">Create admin account</h2>
                <p className="text-haven-text-muted text-sm m-0">This will be the first administrator.</p>
                <FieldGroup label="Display Name">
                  <input className={inputClass} value={displayName} onChange={e => setDisplayName(e.target.value)} placeholder="John Smith" autoFocus />
                </FieldGroup>
                <FieldGroup label="Email">
                  <input className={inputClass} type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="john@company.com" />
                </FieldGroup>
                <FieldGroup label="Password">
                  <input className={inputClass} type="password" value={password} onChange={e => setPassword(e.target.value)} />
                </FieldGroup>
                <FieldGroup label="Confirm Password">
                  <input className={inputClass} type="password" value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)} />
                </FieldGroup>
                {password && confirmPassword && password !== confirmPassword && (
                  <p className="text-haven-danger text-xs m-0">Passwords do not match.</p>
                )}
              </>
            )}

            {step === 2 && (
              <>
                <h2 className="text-haven-text text-lg font-semibold m-0">Connect your first site</h2>
                <p className="text-haven-text-muted text-sm m-0">A site represents a physical location with Haven cameras.</p>
                <FieldGroup label="Site Name">
                  <input className={inputClass} value={siteName} onChange={e => setSiteName(e.target.value)} placeholder="e.g. Downtown Tower" autoFocus />
                </FieldGroup>
                <FieldGroup label="Address (optional)">
                  <input className={inputClass} value={siteAddress} onChange={e => setSiteAddress(e.target.value)} placeholder="123 Main St" />
                </FieldGroup>
              </>
            )}

            {error && (
              <div className="bg-haven-danger/10 border border-haven-danger/30 rounded-md px-3 py-2">
                <p className="text-haven-danger text-sm m-0">{error}</p>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex justify-between px-6 py-4 border-t border-haven-border">
            <button
              className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
              onClick={handleBack}
              disabled={step === 0}
            >
              Back
            </button>
            <button
              className="border-none rounded-md px-5 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
              onClick={handleNext}
              disabled={!canNext() || loading}
            >
              {loading && <Spinner size="sm" />}
              {step === 2 ? (loading ? 'Setting up...' : 'Complete Setup') : 'Next'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

const inputClass = 'w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-3 py-2.5 outline-none focus:border-haven-accent transition-colors'

function FieldGroup({ label, children }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-haven-text-muted text-xs font-medium">{label}</label>
      {children}
    </div>
  )
}
