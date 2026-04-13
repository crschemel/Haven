function FieldGroup({ label, children }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-[#8b949e] text-xs font-medium">{label}</label>
      {children}
    </div>
  )
}

const inputClass = 'w-full bg-haven-bg border border-haven-border rounded-md text-haven-text text-sm px-2.5 py-2 outline-none focus:border-haven-accent transition-colors'

export default function AlertChannelConfig({ channel, config, onChange }) {
  function set(key, value) {
    onChange({ ...config, [key]: value })
  }

  if (channel === 'email') {
    return (
      <div className="flex flex-col gap-3">
        <FieldGroup label="SMTP Host">
          <input className={inputClass} value={config.smtpHost || ''} onChange={e => set('smtpHost', e.target.value)} placeholder="smtp.example.com" />
        </FieldGroup>
        <div className="flex gap-3">
          <FieldGroup label="Port">
            <input className={inputClass} value={config.smtpPort || ''} onChange={e => set('smtpPort', e.target.value)} placeholder="587" />
          </FieldGroup>
          <FieldGroup label="Username">
            <input className={inputClass} value={config.smtpUser || ''} onChange={e => set('smtpUser', e.target.value)} />
          </FieldGroup>
        </div>
        <FieldGroup label="Password">
          <input className={inputClass} type="password" value={config.smtpPass || ''} onChange={e => set('smtpPass', e.target.value)} />
        </FieldGroup>
        <FieldGroup label="Recipient Email">
          <input className={inputClass} value={config.recipient || ''} onChange={e => set('recipient', e.target.value)} placeholder="alerts@company.com" />
        </FieldGroup>
      </div>
    )
  }

  if (channel === 'webhook') {
    return (
      <div className="flex flex-col gap-3">
        <FieldGroup label="Webhook URL">
          <input className={inputClass} value={config.url || ''} onChange={e => set('url', e.target.value)} placeholder="https://hooks.example.com/..." />
        </FieldGroup>
        <FieldGroup label="Custom Headers (JSON)">
          <textarea
            className={`${inputClass} min-h-[60px] resize-y`}
            value={config.headers || ''}
            onChange={e => set('headers', e.target.value)}
            placeholder='{"Authorization": "Bearer ..."}'
          />
        </FieldGroup>
      </div>
    )
  }

  if (channel === 'file') {
    return (
      <FieldGroup label="File Path">
        <input className={inputClass} value={config.filePath || ''} onChange={e => set('filePath', e.target.value)} placeholder="/var/log/haven-alerts.log" />
      </FieldGroup>
    )
  }

  if (channel === 'sms') {
    return (
      <div className="flex flex-col gap-3">
        <FieldGroup label="Twilio Account SID">
          <input className={inputClass} value={config.twilioSid || ''} onChange={e => set('twilioSid', e.target.value)} />
        </FieldGroup>
        <FieldGroup label="Twilio Auth Token">
          <input className={inputClass} type="password" value={config.twilioToken || ''} onChange={e => set('twilioToken', e.target.value)} />
        </FieldGroup>
        <div className="flex gap-3">
          <FieldGroup label="From Number">
            <input className={inputClass} value={config.fromNumber || ''} onChange={e => set('fromNumber', e.target.value)} placeholder="+1..." />
          </FieldGroup>
          <FieldGroup label="To Number">
            <input className={inputClass} value={config.toNumber || ''} onChange={e => set('toNumber', e.target.value)} placeholder="+1..." />
          </FieldGroup>
        </div>
      </div>
    )
  }

  return null
}
