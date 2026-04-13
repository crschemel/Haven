/**
 * Email alert channel via nodemailer.
 *
 * Config shape:
 *   { smtp_host, smtp_port, smtp_user, smtp_pass, to }
 */

import nodemailer from 'nodemailer'

export class EmailChannel {
  async send(violation, camera, site, config) {
    const transporter = _createTransporter(config)

    const missingPpe = typeof violation.missing_ppe === 'string'
      ? violation.missing_ppe
      : JSON.stringify(violation.missing_ppe || violation.missingPpe || [])

    await transporter.sendMail({
      from: config.smtp_user || 'haven@localhost',
      to: config.to,
      subject: `[Haven Alert] PPE Violation - ${camera.name}`,
      text: [
        `PPE Violation Detected`,
        ``,
        `Camera: ${camera.name}`,
        `Site: ${site.name || site.id}`,
        `Time: ${violation.timestamp}`,
        `Missing PPE: ${missingPpe}`,
        `Confidence: ${violation.confidence ?? 'N/A'}`,
        ``,
        `— Haven Monitor`
      ].join('\n')
    })
  }

  async testConnection(config) {
    try {
      const transporter = _createTransporter(config)
      await transporter.verify()
      return { ok: true }
    } catch (err) {
      return { ok: false, error: err.message }
    }
  }
}

function _createTransporter(config) {
  return nodemailer.createTransport({
    host: config.smtp_host,
    port: config.smtp_port || 587,
    secure: config.smtp_port === 465,
    auth: {
      user: config.smtp_user,
      pass: config.smtp_pass
    }
  })
}
