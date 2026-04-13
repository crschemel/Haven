/**
 * File alert channel — appends violations as JSONL.
 *
 * Config shape:
 *   { path }
 */

import { appendFileSync } from 'fs'

export class FileChannel {
  async send(violation, camera, site, config) {
    const entry = {
      timestamp: violation.timestamp,
      camera_id: camera.id,
      camera_name: camera.name,
      site_id: site.id || site.name,
      site_name: site.name || site.id,
      missing_ppe: violation.missing_ppe || violation.missingPpe,
      confidence: violation.confidence,
      recorded_at: new Date().toISOString()
    }

    appendFileSync(config.path, JSON.stringify(entry) + '\n', 'utf-8')
  }

  async testConnection(config) {
    try {
      appendFileSync(config.path, '', 'utf-8')
      return { ok: true }
    } catch (err) {
      return { ok: false, error: err.message }
    }
  }
}
