/**
 * External API server — HTTP server for external integrations.
 *
 * Authenticates via API key (SHA-256 hash comparison).
 * Uses Node's built-in http module (no Express dependency).
 *
 * Default port: 19877
 */

import http from 'http'
import crypto from 'crypto'
import { getDb } from './database.js'
import { getCameraState, getAllCameraStates, getCamerasBySite } from './camera-manager.js'

let server = null

/**
 * Start the API server on the given port.
 */
export function startApiServer(port = 19877) {
  server = http.createServer(async (req, res) => {
    // CORS headers
    res.setHeader('Content-Type', 'application/json')
    res.setHeader('Access-Control-Allow-Origin', '*')
    res.setHeader('Access-Control-Allow-Headers', 'Authorization, Content-Type')

    if (req.method === 'OPTIONS') {
      res.writeHead(204)
      res.end()
      return
    }

    // Authenticate
    const apiKey = _extractApiKey(req)
    if (!apiKey) {
      _json(res, 401, { error: 'Missing API key. Provide via Authorization: Bearer <key>' })
      return
    }

    const keyRecord = _validateApiKey(apiKey)
    if (!keyRecord) {
      _json(res, 403, { error: 'Invalid or revoked API key' })
      return
    }

    // Update last_used_at
    try {
      const db = getDb()
      db.prepare("UPDATE api_key SET last_used_at = datetime('now') WHERE id = ?").run(keyRecord.id)
    } catch { /* ignore */ }

    // Route
    try {
      const url = new URL(req.url, `http://${req.headers.host}`)
      const path = url.pathname

      if (req.method === 'GET' && path === '/api/v1/sites') {
        return _handleListSites(res, keyRecord)
      }

      const siteCamerasMatch = path.match(/^\/api\/v1\/sites\/([^/]+)\/cameras$/)
      if (req.method === 'GET' && siteCamerasMatch) {
        return _handleSiteCameras(res, siteCamerasMatch[1])
      }

      if (req.method === 'GET' && path === '/api/v1/violations') {
        return _handleViolations(res, url.searchParams)
      }

      const cameraStatusMatch = path.match(/^\/api\/v1\/cameras\/([^/]+)\/status$/)
      if (req.method === 'GET' && cameraStatusMatch) {
        return _handleCameraStatus(res, cameraStatusMatch[1])
      }

      _json(res, 404, { error: 'Not found' })
    } catch (err) {
      _json(res, 500, { error: err.message })
    }
  })

  server.listen(port, '127.0.0.1', () => {
    console.log(`[api-server] Listening on http://127.0.0.1:${port}`)
  })

  return server
}

export function stopApiServer() {
  if (server) {
    server.close()
    server = null
  }
}

// ---------------------------------------------------------------- Handlers

function _handleListSites(res, keyRecord) {
  const db = getDb()
  const sites = db.prepare('SELECT * FROM site WHERE org_id = ?').all(keyRecord.org_id)
  _json(res, 200, { sites })
}

function _handleSiteCameras(res, siteId) {
  const db = getDb()
  const cameras = db.prepare('SELECT * FROM camera WHERE site_id = ?').all(siteId)
  // Enrich with live status
  const enriched = cameras.map(c => {
    const state = getCameraState(c.id)
    return {
      ...c,
      live_status: state?.status || 'unknown',
      last_seen: state?.lastSeen || c.last_seen_at
    }
  })
  _json(res, 200, { cameras: enriched })
}

function _handleViolations(res, params) {
  const db = getDb()
  let sql = 'SELECT * FROM violation'
  const conditions = []
  const values = []

  if (params.get('site_id')) {
    conditions.push('site_id = ?')
    values.push(params.get('site_id'))
  }
  if (params.get('camera_id')) {
    conditions.push('camera_id = ?')
    values.push(params.get('camera_id'))
  }
  if (params.get('since')) {
    conditions.push('timestamp > ?')
    values.push(params.get('since'))
  }

  if (conditions.length > 0) {
    sql += ' WHERE ' + conditions.join(' AND ')
  }

  sql += ' ORDER BY timestamp DESC'
  const limit = Math.min(parseInt(params.get('limit') || '200', 10), 1000)
  sql += ' LIMIT ?'
  values.push(limit)

  const violations = db.prepare(sql).all(...values)
  _json(res, 200, { violations })
}

function _handleCameraStatus(res, cameraId) {
  const state = getCameraState(cameraId)
  if (!state) {
    _json(res, 404, { error: 'Camera not found' })
    return
  }
  _json(res, 200, {
    id: state.id,
    name: state.name,
    status: state.status,
    lastSeen: state.lastSeen,
    stats: state.stats
  })
}

// ---------------------------------------------------------------- Helpers

function _extractApiKey(req) {
  const auth = req.headers.authorization
  if (auth && auth.startsWith('Bearer ')) {
    return auth.slice(7)
  }
  return null
}

function _validateApiKey(rawKey) {
  const keyHash = crypto.createHash('sha256').update(rawKey).digest('hex')
  const db = getDb()
  const record = db.prepare(
    'SELECT * FROM api_key WHERE key_hash = ? AND revoked_at IS NULL'
  ).get(keyHash)
  return record || null
}

function _json(res, status, data) {
  res.writeHead(status)
  res.end(JSON.stringify(data))
}
