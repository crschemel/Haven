/**
 * SMS alert channel — Twilio stub/placeholder.
 *
 * Config shape (Twilio):
 *   { account_sid, auth_token, from_number, to_number }
 *
 * This is a placeholder. Full implementation requires the 'twilio' package.
 * Returns a helpful error message if Twilio is not installed.
 */

export class SmsChannel {
  async send(violation, camera, site, config) {
    let twilio
    try {
      twilio = await import('twilio')
    } catch {
      throw new Error('SMS not configured — install the "twilio" package to enable SMS alerts')
    }

    const client = twilio.default(config.account_sid, config.auth_token)
    const missingPpe = typeof violation.missing_ppe === 'string'
      ? violation.missing_ppe
      : JSON.stringify(violation.missing_ppe || violation.missingPpe || [])

    await client.messages.create({
      body: `[Haven] PPE Violation on ${camera.name}: ${missingPpe} at ${violation.timestamp}`,
      from: config.from_number,
      to: config.to_number
    })
  }

  async testConnection(config) {
    try {
      await import('twilio')
    } catch {
      return { ok: false, error: 'SMS not configured — install the "twilio" package to enable SMS alerts' }
    }

    if (!config.account_sid || !config.auth_token) {
      return { ok: false, error: 'Missing Twilio credentials (account_sid, auth_token)' }
    }

    return { ok: true, message: 'Twilio credentials provided (not verified until first send)' }
  }
}
