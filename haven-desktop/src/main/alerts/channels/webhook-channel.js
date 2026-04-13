/**
 * Webhook alert channel — HTTP POST to a URL.
 * Supports Slack-compatible format.
 *
 * Config shape:
 *   { url, headers?, body_template? }
 *
 * body_template placeholders: {{camera_name}}, {{site_name}}, {{timestamp}}, {{missing_ppe}}, {{confidence}}
 * If no body_template is provided, a Slack-compatible payload is sent.
 */

import http from 'http'
import https from 'https'

export class WebhookChannel {
  async send(violation, camera, site, config) {
    const missingPpe = typeof violation.missing_ppe === 'string'
      ? violation.missing_ppe
      : JSON.stringify(violation.missing_ppe || violation.missingPpe || [])

    let body
    if (config.body_template) {
      body = config.body_template
        .replace(/\{\{camera_name\}\}/g, camera.name)
        .replace(/\{\{site_name\}\}/g, site.name || site.id)
        .replace(/\{\{timestamp\}\}/g, violation.timestamp)
        .replace(/\{\{missing_ppe\}\}/g, missingPpe)
        .replace(/\{\{confidence\}\}/g, String(violation.confidence ?? 'N/A'))
    } else {
      // Slack-compatible format
      body = JSON.stringify({
        text: `*PPE Violation Detected*\n*Camera:* ${camera.name}\n*Site:* ${site.name || site.id}\n*Time:* ${violation.timestamp}\n*Missing PPE:* ${missingPpe}\n*Confidence:* ${violation.confidence ?? 'N/A'}`
      })
    }

    return _post(config.url, body, config.headers)
  }

  async testConnection(config) {
    try {
      const body = JSON.stringify({ text: 'Haven alert test - connection successful' })
      await _post(config.url, body, config.headers)
      return { ok: true }
    } catch (err) {
      return { ok: false, error: err.message }
    }
  }
}

function _post(url, body, customHeaders = {}) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url)
    const transport = parsed.protocol === 'https:' ? https : http

    const headers = {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
      ...customHeaders
    }

    const req = transport.request({
      hostname: parsed.hostname,
      port: parsed.port,
      path: parsed.pathname + parsed.search,
      method: 'POST',
      headers,
      timeout: 10000
    }, res => {
      let data = ''
      res.on('data', c => { data += c })
      res.on('end', () => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(data)
        } else {
          reject(new Error(`Webhook returned HTTP ${res.statusCode}: ${data}`))
        }
      })
    })

    req.on('error', reject)
    req.on('timeout', () => { req.destroy(); reject(new Error('Webhook timeout')) })
    req.write(body)
    req.end()
  })
}
