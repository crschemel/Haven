/**
 * AlertDispatcher — evaluates violations against alert rules and dispatches notifications.
 *
 * Maintains an in-memory cooldown map to prevent alert storms.
 * Default cooldown: 60 seconds per rule per camera.
 */

import { getDb } from '../database.js'
import { getChannel } from './channel-registry.js'

const COOLDOWN_MS = 60 * 1000
// Key: `${ruleId}:${cameraId}` -> last fired timestamp
const cooldowns = new Map()

let mainWindow = null

export function setWindow(win) {
  mainWindow = win
}

function push(channel, data) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, data)
  }
}

/**
 * Evaluate a new violation against all enabled alert rules for its site.
 */
export function evaluate(violation, camera, site) {
  const db = getDb()
  const rules = db.prepare(
    'SELECT * FROM alert_rule WHERE site_id = ? AND enabled = 1'
  ).all(violation.siteId || site.id)

  for (const rule of rules) {
    // Check PPE class match if rule has specific classes
    if (rule.ppe_classes) {
      const ruleClasses = JSON.parse(rule.ppe_classes)
      const missingPpe = typeof violation.missing_ppe === 'string'
        ? JSON.parse(violation.missing_ppe)
        : (violation.missing_ppe || violation.missingPpe || [])
      const match = ruleClasses.some(cls => missingPpe.includes(cls))
      if (!match) continue
    }

    // Check cooldown
    const cooldownKey = `${rule.id}:${camera.id}`
    const lastFired = cooldowns.get(cooldownKey) || 0
    if (Date.now() - lastFired < COOLDOWN_MS) continue

    // Dispatch
    const channel = getChannel(rule.channel)
    if (!channel) continue

    const config = JSON.parse(rule.config)
    cooldowns.set(cooldownKey, Date.now())

    // Fire async — don't block the polling loop
    channel.send(violation, camera, site, config)
      .then(() => {
        push('alert:fired', {
          ruleId: rule.id,
          ruleName: rule.name,
          channel: rule.channel,
          cameraId: camera.id,
          cameraName: camera.name,
          siteId: violation.siteId || site.id,
          timestamp: new Date().toISOString()
        })
      })
      .catch(err => {
        console.error(`[alert-dispatcher] Failed to send via ${rule.channel}:`, err.message)
      })
  }
}
