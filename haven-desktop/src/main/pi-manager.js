/**
 * PiManager — owns all HTTP connections to Raspberry Pis.
 *
 * Each registered Pi gets polled on staggered intervals:
 *   - /health    every 10s  → determines online/offline status
 *   - /violations every 3s  → new violations since last check
 *   - /stats      every 5s  → CPU, RAM, temp, FPS, service status
 *
 * Results are pushed to the renderer via mainWindow.webContents.send().
 */

import http from 'http'

// Will be set by index.js after window is created
let mainWindow = null

export function setWindow(win) {
  mainWindow = win
}

// In-memory Pi registry: id → PiState
const pis = new Map()

// In-memory violation buffer: id → Violation[] (max 500 per Pi)
const violationBuffers = new Map()
const MAX_VIOLATIONS_PER_PI = 500

function push(channel, data) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, data)
  }
}

// ---------------------------------------------------------------- Pi lifecycle

export function addPi({ id, name, ip, port = 8765 }) {
  if (pis.has(id)) return

  const state = {
    id, name, ip, port,
    status: 'unknown',
    lastSeen: null,
    lastViolationTimestamp: null,
    stats: null,
    _timers: []
  }
  pis.set(id, state)
  violationBuffers.set(id, [])

  // Stagger start by 300ms × index to avoid thundering herd
  const index = pis.size - 1
  setTimeout(() => _startPolling(id), index * 300)
}

export function removePi(id) {
  const state = pis.get(id)
  if (!state) return
  state._timers.forEach(t => clearInterval(t))
  pis.delete(id)
  violationBuffers.delete(id)
}

export function getPiState(id) {
  const s = pis.get(id)
  if (!s) return null
  const { _timers, ...safe } = s
  return safe
}

export function getAllPiStates() {
  return [...pis.values()].map(({ _timers, ...safe }) => safe)
}

export function getViolations(id, limit = 200) {
  const buf = violationBuffers.get(id) || []
  return buf.slice(-limit)
}

// ---------------------------------------------------------------- Polling

function _startPolling(id) {
  const state = pis.get(id)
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
  const state = pis.get(id)
  if (!state) return
  try {
    const data = await _get(state, '/health', 5000)
    const wasOffline = state.status !== 'online'
    state.status = 'online'
    state.lastSeen = new Date().toISOString()
    if (wasOffline) {
      push('pi:status', { id, status: 'online', name: data.pi_name || state.name })
    }
  } catch {
    if (state.status !== 'offline') {
      state.status = 'offline'
      push('pi:status', { id, status: 'offline' })
    }
  }
}

async function _pollViolations(id) {
  const state = pis.get(id)
  if (!state || state.status === 'offline') return

  const since = state.lastViolationTimestamp
  const url = since ? `/violations?since=${encodeURIComponent(since)}` : '/violations?limit=50'

  try {
    const data = await _get(state, url, 5000)
    const newViolations = data.violations || []
    if (newViolations.length === 0) return

    // Update last timestamp
    state.lastViolationTimestamp = newViolations[newViolations.length - 1].timestamp

    // Append to buffer, trim to max
    const buf = violationBuffers.get(id)
    const combined = [...buf, ...newViolations.map(v => ({ ...v, piId: id, piName: state.name }))]
    violationBuffers.set(id, combined.slice(-MAX_VIOLATIONS_PER_PI))

    push('violations:new', { id, violations: newViolations.map(v => ({ ...v, piId: id, piName: state.name })) })
  } catch {
    // Silently skip on error — health check will mark offline if needed
  }
}

async function _pollStats(id) {
  const state = pis.get(id)
  if (!state || state.status === 'offline') return
  try {
    const data = await _get(state, '/stats', 5000)
    state.stats = data
    push('stats:update', { id, stats: data })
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
    return { ok: true, pi_name: data.pi_name }
  } catch (e) {
    return { ok: false, error: e.message }
  }
}

// ---------------------------------------------------------------- Stream proxy
// Routes renderer MJPEG requests through localhost so webSecurity can stay on.
// Renderer uses http://127.0.0.1:PROXY_PORT/stream/:piId instead of Pi IP directly.

const PROXY_PORT = 19876

export function startStreamProxy() {
  const server = http.createServer((req, res) => {
    const match = req.url.match(/^\/stream\/(.+)$/)
    if (!match) {
      res.writeHead(404)
      res.end('Not found')
      return
    }

    const state = pis.get(match[1])
    if (!state) {
      res.writeHead(404)
      res.end('Pi not found')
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

export function getProxyStreamUrl(piId) {
  return `http://127.0.0.1:${PROXY_PORT}/stream/${piId}`
}

export async function serviceAction(id, action) {
  const state = pis.get(id)
  if (!state) throw new Error('Pi not found')

  return new Promise((resolve, reject) => {
    const body = ''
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
