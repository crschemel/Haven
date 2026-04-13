import { useState, useMemo, useEffect } from 'react'
import { useApp } from '../context/AppContext'

const IP_REGEX = /^(\d{1,3}\.){3}\d{1,3}$/

function validateName(name) {
  if (!name.trim()) return 'Name is required.'
  return null
}

function validateIp(ip) {
  if (!ip.trim()) return 'IP address is required.'
  if (!IP_REGEX.test(ip.trim())) return 'Invalid IP format (e.g. 192.168.1.50).'
  const parts = ip.trim().split('.').map(Number)
  if (parts.some(p => p > 255)) return 'Each IP octet must be 0-255.'
  return null
}

function validatePort(port) {
  const num = parseInt(port, 10)
  if (isNaN(num)) return 'Port must be a number.'
  if (num < 1 || num > 65535) return 'Port must be 1-65535.'
  return null
}

export default function AddPiModal({ onClose }) {
  const { addPi } = useApp()
  const [name, setName] = useState('')
  const [ip, setIp] = useState('')
  const [port, setPort] = useState('8765')
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [touched, setTouched] = useState({})
  const [visible, setVisible] = useState(false)

  // Animate in
  useEffect(() => {
    requestAnimationFrame(() => setVisible(true))
  }, [])

  const nameErr = touched.name ? validateName(name) : null
  const ipErr = touched.ip ? validateIp(ip) : null
  const portErr = touched.port ? validatePort(port) : null

  const isValid = useMemo(() => {
    return !validateName(name) && !validateIp(ip) && !validatePort(port)
  }, [name, ip, port])

  function handleBlur(field) {
    setTouched(prev => ({ ...prev, [field]: true }))
  }

  function handleClose() {
    setVisible(false)
    setTimeout(onClose, 200)
  }

  async function handleTest() {
    setTesting(true)
    setTestResult(null)
    setError('')
    try {
      const ok = await window.haven.testConnection(ip.trim(), parseInt(port))
      setTestResult(ok ? 'ok' : 'fail')
      if (!ok) setError('Could not reach the Pi at that address.')
    } catch {
      setTestResult('fail')
      setError('Connection test failed.')
    } finally {
      setTesting(false)
    }
  }

  async function handleSave() {
    setTouched({ name: true, ip: true, port: true })
    if (!isValid) return
    setSaving(true)
    setError('')
    try {
      await addPi({ name: name.trim(), ip: ip.trim(), port: parseInt(port) || 8765 })
      handleClose()
    } catch (e) {
      setError(e?.message || 'Failed to add camera.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className={`fixed inset-0 bg-black/60 flex items-center justify-center z-[100] transition-opacity duration-200 ${visible ? 'opacity-100' : 'opacity-0'}`}
      onClick={e => e.target === e.currentTarget && handleClose()}
    >
      <div className={`bg-haven-surface border border-haven-border rounded-[10px] w-[380px] overflow-hidden transition-all duration-200 ${visible ? 'scale-100 opacity-100' : 'scale-95 opacity-0'}`}>
        {/* Header */}
        <div className="flex items-center justify-between px-[18px] py-3.5 border-b border-haven-border">
          <span className="text-haven-text font-semibold text-[15px]">Add Camera</span>
          <button
            className="bg-transparent border-none text-haven-text-muted hover:text-haven-text cursor-pointer text-xl leading-none p-0 transition-colors"
            onClick={handleClose}
          >
            &times;
          </button>
        </div>

        {/* Body */}
        <div className="px-[18px] py-4 flex flex-col gap-3">
          <FieldGroup
            label="Camera Name"
            error={nameErr}
          >
            <input
              className={`w-full bg-haven-bg border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none transition-colors focus:border-haven-accent ${nameErr ? 'border-haven-danger' : 'border-haven-border'}`}
              value={name}
              onChange={e => setName(e.target.value)}
              onBlur={() => handleBlur('name')}
              placeholder="e.g. Site A - East Gate"
              autoFocus
            />
          </FieldGroup>

          <FieldGroup
            label="Pi IP Address"
            error={ipErr}
          >
            <input
              className={`w-full bg-haven-bg border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none transition-colors focus:border-haven-accent ${ipErr ? 'border-haven-danger' : 'border-haven-border'}`}
              value={ip}
              onChange={e => setIp(e.target.value)}
              onBlur={() => handleBlur('ip')}
              placeholder="e.g. 192.168.1.50"
            />
          </FieldGroup>

          <FieldGroup
            label="Port"
            error={portErr}
          >
            <input
              className={`w-full bg-haven-bg border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none transition-colors focus:border-haven-accent ${portErr ? 'border-haven-danger' : 'border-haven-border'}`}
              value={port}
              onChange={e => setPort(e.target.value)}
              onBlur={() => handleBlur('port')}
              placeholder="8765"
            />
          </FieldGroup>

          {error && <p className="text-red-400 text-xs m-0">{error}</p>}
          {testResult === 'ok' && <p className="text-haven-success text-xs m-0">Connection successful!</p>}
        </div>

        {/* Footer */}
        <div className="flex gap-2 justify-end px-[18px] py-3 border-t border-haven-border">
          <button
            className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            onClick={handleTest}
            disabled={testing || !!validateIp(ip)}
          >
            {testing ? 'Testing...' : 'Test Connection'}
          </button>
          <button
            className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-accent text-white hover:bg-orange-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            onClick={handleSave}
            disabled={saving || !isValid}
          >
            {saving ? 'Adding...' : 'Add Camera'}
          </button>
        </div>
      </div>
    </div>
  )
}

function FieldGroup({ label, error, children }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-[#8b949e] text-xs font-medium">{label}</label>
      {children}
      {error && <span className="text-haven-danger text-[11px]">{error}</span>}
    </div>
  )
}
