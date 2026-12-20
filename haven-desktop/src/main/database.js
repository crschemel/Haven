/**
 * Database layer — SQLite via sql.js (pure WASM, no native compilation).
 *
 * Wraps sql.js with a better-sqlite3-compatible API so the rest of the
 * codebase can use db.prepare(sql).run/get/all without changes.
 */

import { app } from 'electron'
import { join } from 'path'
import { writeFileSync, existsSync, readFileSync } from 'fs'
import initSqlJs from 'sql.js'

let db = null
let dbPath = null
let sqlJsDb = null

/**
 * Persist the in-memory database to disk.
 */
function _save() {
  if (!sqlJsDb || !dbPath) return
  const data = sqlJsDb.export()
  writeFileSync(dbPath, Buffer.from(data))
}

/**
 * Statement wrapper that mimics better-sqlite3's prepared statement API.
 */
class StatementWrapper {
  constructor(sqlJsDb, sql, saveFn) {
    this._db = sqlJsDb
    this._sql = sql
    this._save = saveFn
  }

  run(...params) {
    const flat = params.length === 1 && Array.isArray(params[0]) ? params[0] : params
    this._db.run(this._sql, flat)
    this._save()
    return { changes: this._db.getRowsModified() }
  }

  get(...params) {
    const flat = params.length === 1 && Array.isArray(params[0]) ? params[0] : params
    const stmt = this._db.prepare(this._sql)
    try {
      stmt.bind(flat.length > 0 ? flat : undefined)
      if (stmt.step()) {
        return stmt.getAsObject()
      }
      return undefined
    } finally {
      stmt.free()
    }
  }

  all(...params) {
    const flat = params.length === 1 && Array.isArray(params[0]) ? params[0] : params
    const results = []
    const stmt = this._db.prepare(this._sql)
    try {
      stmt.bind(flat.length > 0 ? flat : undefined)
      while (stmt.step()) {
        results.push(stmt.getAsObject())
      }
    } finally {
      stmt.free()
    }
    return results
  }
}

/**
 * Database wrapper that mimics better-sqlite3's API.
 */
class DatabaseWrapper {
  constructor(sqlJsDb, dbPath) {
    this._db = sqlJsDb
    this._dbPath = dbPath
  }

  prepare(sql) {
    return new StatementWrapper(this._db, sql, () => _save())
  }

  exec(sql) {
    this._db.exec(sql)
    _save()
  }

  pragma(pragmaStr) {
    const sql = `PRAGMA ${pragmaStr}`
    try {
      const stmt = this._db.prepare(sql)
      if (stmt.step()) {
        const result = stmt.getAsObject()
        stmt.free()
        return Object.values(result)[0]
      }
      stmt.free()
    } catch {
      // Some pragmas (like journal_mode=WAL) don't return in sql.js / are no-ops
    }
    return undefined
  }

  transaction(fn) {
    const self = this
    return function (...args) {
      self._db.exec('BEGIN TRANSACTION')
      try {
        const result = fn.apply(this, args)
        self._db.exec('COMMIT')
        _save()
        return result
      } catch (err) {
        try { self._db.exec('ROLLBACK') } catch { /* already rolled back */ }
        throw err
      }
    }
  }

  close() {
    _save()
    this._db.close()
  }
}

/**
 * Initialize the database. Must be called before any other DB access.
 * Runs pending migrations automatically. Returns a promise.
 */
export async function initDatabase() {
  dbPath = join(app.getPath('userData'), 'haven.db')

  const SQL = await initSqlJs()

  // Load existing database or create new one
  if (existsSync(dbPath)) {
    const buffer = readFileSync(dbPath)
    sqlJsDb = new SQL.Database(buffer)
  } else {
    sqlJsDb = new SQL.Database()
  }

  db = new DatabaseWrapper(sqlJsDb, dbPath)

  // WAL mode is not supported by sql.js (in-memory), skip it
  db.pragma('foreign_keys = ON')

  _runMigrations()
  return db
}

/**
 * Get the database instance. Throws if not initialized.
 */
export function getDb() {
  if (!db) throw new Error('Database not initialized — call initDatabase() first')
  return db
}

/**
 * Inline migrations — bundled so they work regardless of __dirname at runtime.
 * To add a new migration, append an entry to this array.
 */
const MIGRATIONS = [
  {
    name: '001-initial-schema.sql',
    sql: `
CREATE TABLE IF NOT EXISTS org (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES org(id),
  email TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin', 'operator')),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS session (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS site (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES org(id),
  name TEXT NOT NULL,
  address TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS camera (
  id TEXT PRIMARY KEY,
  site_id TEXT NOT NULL REFERENCES site(id),
  name TEXT NOT NULL,
  ip TEXT NOT NULL,
  port INTEGER NOT NULL DEFAULT 8765,
  status TEXT NOT NULL DEFAULT 'unknown',
  last_seen_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS alert_rule (
  id TEXT PRIMARY KEY,
  site_id TEXT NOT NULL REFERENCES site(id),
  name TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  channel TEXT NOT NULL CHECK (channel IN ('email', 'sms', 'webhook', 'file')),
  config TEXT NOT NULL,
  ppe_classes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS api_key (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES org(id),
  name TEXT NOT NULL,
  key_hash TEXT NOT NULL,
  key_prefix TEXT NOT NULL,
  permissions TEXT NOT NULL DEFAULT '["read"]',
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  last_used_at TEXT,
  revoked_at TEXT
);

CREATE TABLE IF NOT EXISTS violation (
  id TEXT PRIMARY KEY,
  camera_id TEXT NOT NULL REFERENCES camera(id),
  site_id TEXT NOT NULL REFERENCES site(id),
  timestamp TEXT NOT NULL,
  duration_seconds REAL,
  missing_ppe TEXT NOT NULL,
  confidence REAL,
  person_bbox TEXT,
  acknowledged INTEGER NOT NULL DEFAULT 0,
  acknowledged_by TEXT REFERENCES user(id),
  synced_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_violation_camera ON violation(camera_id);
CREATE INDEX IF NOT EXISTS idx_violation_site ON violation(site_id);
CREATE INDEX IF NOT EXISTS idx_violation_timestamp ON violation(timestamp DESC);
`
  }
]

/**
 * Migration runner. Tracks applied migrations in the _migrations table.
 */
function _runMigrations() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS _migrations (
      name TEXT PRIMARY KEY,
      applied_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
  `)

  const applied = new Set(
    db.prepare('SELECT name FROM _migrations').all().map(r => r.name)
  )

  for (const { name, sql } of MIGRATIONS) {
    if (applied.has(name)) continue

    db.exec(sql)
    db.prepare('INSERT INTO _migrations (name) VALUES (?)').run(name)

    console.log(`[database] Applied migration: ${name}`)
  }
}
