/**
 * CameraManager — owns all HTTP connections to Haven cameras (Raspberry Pis).
 *
 * Each registered camera gets polled on staggered intervals:
 *   - /health     every 10s  -> determines online/offline status
 *   - /violations  every 3s  -> new violations since last check
 *   - /stats       every 5s  -> CPU, RAM, temp, FPS, service status
 *
 * Results are pushed to the renderer via mainWindow.webContents.send().
 * Violations are persisted to SQLite.
 */

import http from 'http'
import crypto from 'crypto'
import { getDb } from './database.js'

// Will be set by index.js after window is created
let mainWindow = null
let alertDispatcher = null

export function setWindow(win) {
  mainWindow = win
}

export function setAlertDispatcher(dispatcher) {
  alertDispatcher = dispatcher
}

// In-memory camera registry: id -> CameraState
const cameras = new Map()

// In-memory violation buffer: id -> Violation[] (max 500 per camera)
const violationBuffers = new Map()
const MAX_VIOLATIONS_PER_CAMERA = 500

function push(channel, data) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, data)
  }
}

// ---------------------------------------------------------------- Camera lifecycle

export function addCamera({ id, name, ip, port = 8765, siteId }) {
  if (cameras.has(id)) return

  const state = {
    id, name, ip, port, siteId,
    status: 'unknown',
    lastSeen: null,
    lastViolationTimestamp: null,
    stats: null,
    _timers: []
  }
  cameras.set(id, state)
  violationBuffers.set(id, [])

  // Stagger start by 300ms x index to avoid thundering herd
  const index = cameras.size - 1
  setTimeout(() => _startPolling(id), index * 300)
}

export function removeCamera(id) {
  const state = cameras.get(id)
  if (!state) return
  state._timers.forEach(t => clearInterval(t))
  cameras.delete(id)
  violationBuffers.delete(id)
}

export function getCameraState(id) {
  const s = cameras.get(id)
  if (!s) return null
  const { _timers, ...safe } = s
  return safe
}

export function getAllCameraStates() {
  return [...cameras.values()].map(({ _timers, ...safe }) => safe)
}

export function getCamerasBySite(siteId) {
  return [...cameras.values()]
    .filter(c => c.siteId === siteId)
    .map(({ _timers, ...safe }) => safe)
}

export function getViolations(id, limit = 200) {
  const buf = violationBuffers.get(id) || []
  return buf.slice(-limit)
}

/**
 * Load cameras from the SQLite database and start polling each one.
 */
export function loadCamerasFromDb() {
  const db = getDb()
  const rows = db.prepare('SELECT * FROM camera').all()
  for (const row of rows) {
    addCamera({
      id: row.id,
      name: row.name,
      ip: row.ip,
      port: row.port,
      siteId: row.site_id
    })
  }
  console.log(`[camera-manager] Loaded ${rows.length} cameras from database`)
}

// ---------------------------------------------------------------- Polling

function _startPolling(id) {
  const state = cameras.get(id)
  if (!state) return

  // Health: every 10s
  _pollHealth(id)
  state._timers.push(setInterval(() => _pollHealth(id), 10000))

  // Violations: every 3s
  _pollViolations(id)
  state._timers.push(setInterval(() => _pollViolations(id), 3000))

  // Stats: every 5s
  _pollStats(id)
  state._timers.push(setInterval(() => _pollStats(id), 5000))
}

async function _pollHealth(id) {
  const state = cameras.get(id)
  if (!state) return
  try {
    const data = await _get(state, '/health', 5000)
    const wasOffline = state.status !== 'online'
    state.status = 'online'
    state.lastSeen = new Date().toISOString()

    // Update status in DB
    try {
      const db = getDb()
      db.prepare('UPDATE camera SET status = ?, last_seen_at = ? WHERE id = ?')
        .run('online', state.lastSeen, id)
    } catch { /* ignore DB errors during polling */ }

    if (wasOffline) {
      push('camera:status', { id, status: 'online', name: data.pi_name || state.name, siteId: state.siteId })
      // On reconnect, sync queued violations
      _syncMissedViolations(id)
    }
  } catch {
    if (state.status !== 'offline') {
      state.status = 'offline'
      try {
        const db = getDb()
        db.prepare('UPDATE camera SET status = ? WHERE id = ?').run('offline', id)
      } catch { /* ignore */ }
      push('camera:status', { id, status: 'offline', siteId: state.siteId })
    }
  }
}

async function _syncMissedViolations(id) {
  const state = cameras.get(id)
  if (!state || state.status !== 'online') return

  // Find the latest violation timestamp we have for this camera
  try {
    const db = getDb()
    const latest = db.prepare(
      'SELECT timestamp FROM violation WHERE camera_id = ? ORDER BY timestamp DESC LIMIT 1'
    ).get(id)

    if (latest) {
      const url = `/violations?since=${encodeURIComponent(latest.timestamp)}`
      const data = await _get(state, url, 10000)
      const violations = data.violations || []
      if (violations.length > 0) {
        _persistViolations(id, violations)
        console.log(`[camera-manager] Synced ${violations.length} missed violations for camera ${id}`)
      }
    }
  } catch {
    // Sync is best-effort
  }
}

async function _pollViolations(id) {
  const state = cameras.get(id)
  if (!state || state.status === 'offline') return

  const since = state.lastViolationTimestamp
  const url = since ? `/violations?since=${encodeURIComponent(since)}` : '/violations?limit=50'

  try {
    const data = await _get(state, url, 5000)
    const newViolations = data.violations || []
    if (newViolations.length === 0) return

    // Update last timestamp
    state.lastViolationTimestamp = newViolations[newViolations.length - 1].timestamp

    // Persist to SQLite
    _persistViolations(id, newViolations)

    // Append to in-memory buffer
    const buf = violationBuffers.get(id)
    const enriched = newViolations.map(v => ({
      ...v,
      cameraId: id,
      cameraName: state.name,
      siteId: state.siteId
    }))
    const combined = [...buf, ...enriched]
    violationBuffers.set(id, combined.slice(-MAX_VIOLATIONS_PER_CAMERA))

    push('violations:new', { id, violations: enriched })

    // Evaluate alert rules for each new violation
    if (alertDispatcher) {
      for (const v of enriched) {
        try {
          alertDispatcher.evaluate(v, state, { id: state.siteId })
        } catch {
          // Alert evaluation is best-effort
        }
      }
    }
  } catch {
    // Silently skip on error — health check will mark offline if needed
  }
}

function _persistViolations(cameraId, violations) {
  try {
    const db = getDb()
    const state = cameras.get(cameraId)
    const siteId = state?.siteId
    if (!siteId) return

    const insert = db.prepare(`
      INSERT OR IGNORE INTO violation (id, camera_id, site_id, timestamp, duration_seconds, missing_ppe, confidence, person_bbox)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `)

    const tx = db.transaction(() => {
      for (const v of violations) {
        insert.run(
          v.id || crypto.randomUUID(),
          cameraId,
          siteId,
          v.timestamp,
          v.duration_seconds ?? null,
          typeof v.missing_ppe === 'string' ? v.missing_ppe : JSON.stringify(v.missing_ppe || []),
          v.confidence ?? null,
          v.person_bbox ? JSON.stringify(v.person_bbox) : null
        )
      }
    })
    tx()
  } catch (err) {
    console.error('[camera-manager] Failed to persist violations:', err.message)
  }
}

async function _pollStats(id) {
  const state = cameras.get(id)
  if (!state || state.status === 'offline') return
  try {
    const data = await _get(state, '/stats', 5000)
    state.stats = data
    push('stats:update', { id, stats: data, siteId: state.siteId })
  } catch {
    // Silent
  }
}

// ---------------------------------------------------------------- HTTP helper

function _get(state, path, timeout = 5000) {
  return new Promise((resolve, reject) => {
    const options = {
      hostname: state.ip,
      port: state.port,
      path,
      method: 'GET',
      timeout
    }
    const req = http.request(options, res => {
      let body = ''
      res.on('data', chunk => { body += chunk })
      res.on('end', () => {
        try {
          resolve(JSON.parse(body))
        } catch {
          reject(new Error('Invalid JSON'))
        }
      })
    })
    req.on('error', reject)
    req.on('timeout', () => { req.destroy(); reject(new Error('Timeout')) })
    req.end()
  })
}

export async function testConnection(ip, port = 8765) {
  const state = { ip, port }
  try {
    const data = await _get(state, '/health', 4000)
    return { ok: true, name: data.pi_name }
  } catch (e) {
    return { ok: false, error: e.message }
  }
}

// ---------------------------------------------------------------- Stream proxy
// Routes renderer MJPEG requests through localhost so webSecurity can stay on.
// Renderer uses http://127.0.0.1:PROXY_PORT/stream/:cameraId instead of camera IP directly.

const PROXY_PORT = 19876

export function startStreamProxy() {
  const server = http.createServer((req, res) => {
    const match = req.url.match(/^\/stream\/(.+)$/)
    if (!match) {
      res.writeHead(404)
      res.end('Not found')
      return
    }

    const state = cameras.get(match[1])
    if (!state) {
      res.writeHead(404)
      res.end('Camera not found')
      return
    }

    const upstream = http.request(
      { hostname: state.ip, port: state.port, path: '/stream', method: 'GET' },
      (upRes) => {
        res.writeHead(upRes.statusCode, upRes.headers)
        upRes.pipe(res)
        req.on('close', () => upRes.destroy())
      }
    )
    upstream.on('error', () => { try { res.writeHead(502); res.end() } catch {} })
    upstream.end()
  })

  server.listen(PROXY_PORT, '127.0.0.1')
}

export function getProxyStreamUrl(cameraId) {
  return `http://127.0.0.1:${PROXY_PORT}/stream/${cameraId}`
}

export async function serviceAction(id, action) {
  const state = cameras.get(id)
  if (!state) throw new Error('Camera not found')

  return new Promise((resolve, reject) => {
    const options = {
      hostname: state.ip,
      port: state.port,
      path: `/service/${action}`,
      method: 'POST',
      timeout: 10000,
      headers: { 'Content-Length': 0 }
    }
    const req = http.request(options, res => {
      let data = ''
      res.on('data', c => { data += c })
      res.on('end', () => {
        if (res.statusCode === 200) resolve(JSON.parse(data))
        else reject(new Error(`HTTP ${res.statusCode}: ${data}`))
      })
    })
    req.on('error', reject)
    req.on('timeout', () => { req.destroy(); reject(new Error('Timeout')) })
    req.end()
  })
}
