import { ipcMain } from 'electron'
import { v4 as uuidv4 } from 'crypto'
import { getPis, savePis } from './store.js'
import {
  addPi, removePi, getPiState, getAllPiStates,
  getViolations, testConnection, serviceAction, getProxyStreamUrl
} from './pi-manager.js'

// crypto.randomUUID is available in Node 15+ without a package
function newId() {
  return Math.random().toString(36).slice(2) + Date.now().toString(36)
}

export function registerHandlers() {
  // --- Pi registry ---

  ipcMain.handle('pis:get', () => {
    return getAllPiStates()
  })

  ipcMain.handle('pis:add', (_, { name, ip, port = 8765 }) => {
    const id = newId()
    const pi = { id, name, ip, port }
    addPi(pi)
    // Persist
    const saved = getPis()
    saved.push({ id, name, ip, port })
    savePis(saved)
    return pi
  })

  ipcMain.handle('pis:remove', (_, id) => {
    removePi(id)
    savePis(getPis().filter(p => p.id !== id))
  })

  ipcMain.handle('pis:test', (_, { ip, port }) => {
    return testConnection(ip, port)
  })

  // --- Violations ---

  ipcMain.handle('violations:get', (_, { piId, limit = 200 } = {}) => {
    if (piId) return getViolations(piId, limit)
    // All Pis, sorted by timestamp descending
    const all = getAllPiStates()
      .flatMap(pi => getViolations(pi.id, limit))
      .sort((a, b) => b.timestamp.localeCompare(a.timestamp))
      .slice(0, limit)
    return all
  })

  // --- Stats ---

  ipcMain.handle('stats:get', (_, id) => {
    const state = getPiState(id)
    return state?.stats ?? null
  })

  // --- Stream proxy ---

  ipcMain.handle('stream:getUrl', (_, piId) => {
    return getProxyStreamUrl(piId)
  })

  // --- Service control ---

  ipcMain.handle('service:action', async (_, { piId, action }) => {
    return serviceAction(piId, action)
  })
}
