/**
 * Database layer — SQLite via better-sqlite3.
 *
 * Stores all Haven data: orgs, users, sessions, sites, cameras,
 * violations, alert rules, and API keys.
 */

import { app } from 'electron'
import { join } from 'path'
import { readFileSync, readdirSync } from 'fs'
import Database from 'better-sqlite3'

let db = null

/**
 * Initialize the database. Must be called before any other DB access.
 * Runs pending migrations automatically.
 */
export function initDatabase() {
  const dbPath = join(app.getPath('userData'), 'haven.db')
  db = new Database(dbPath)

  // Enable WAL mode for better concurrent read performance
  db.pragma('journal_mode = WAL')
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
 * Migration runner. Tracks applied migrations in the _migrations table.
 * Migration files live in ./migrations/ and are applied in alphabetical order.
 */
function _runMigrations() {
  // Ensure the _migrations tracking table exists
  db.exec(`
    CREATE TABLE IF NOT EXISTS _migrations (
      name TEXT PRIMARY KEY,
      applied_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
  `)

  const applied = new Set(
    db.prepare('SELECT name FROM _migrations').all().map(r => r.name)
  )

  // Read migration files from the migrations directory
  const migrationsDir = join(__dirname, 'migrations')
  let files
  try {
    files = readdirSync(migrationsDir)
      .filter(f => f.endsWith('.sql'))
      .sort()
  } catch {
    // No migrations directory — nothing to do
    return
  }

  for (const file of files) {
    if (applied.has(file)) continue

    const sql = readFileSync(join(migrationsDir, file), 'utf-8')

    // Run each migration inside a transaction
    const migrate = db.transaction(() => {
      db.exec(sql)
      db.prepare('INSERT INTO _migrations (name) VALUES (?)').run(file)
    })
    migrate()

    console.log(`[database] Applied migration: ${file}`)
  }
}
