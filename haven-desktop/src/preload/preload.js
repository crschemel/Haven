import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('haven', {
  // Pi registry
  getPis: () => ipcRenderer.invoke('pis:get'),
  addPi: (config) => ipcRenderer.invoke('pis:add', config),
  removePi: (id) => ipcRenderer.invoke('pis:remove', id),
  testConnection: (ip, port) => ipcRenderer.invoke('pis:test', { ip, port }),

  // Violations
  getViolations: (opts) => ipcRenderer.invoke('violations:get', opts),

  // Stats
  getStats: (id) => ipcRenderer.invoke('stats:get', id),

  // Service control
  serviceAction: (piId, action) => ipcRenderer.invoke('service:action', { piId, action }),

  // Stream proxy — returns a localhost URL safe to use with webSecurity: true
  getStreamUrl: (piId) => ipcRenderer.invoke('stream:getUrl', piId),

  // Push events from main → renderer
  onViolationsNew: (cb) => {
    ipcRenderer.on('violations:new', (_, data) => cb(data))
    return () => ipcRenderer.removeAllListeners('violations:new')
  },
  onStatsUpdate: (cb) => {
    ipcRenderer.on('stats:update', (_, data) => cb(data))
    return () => ipcRenderer.removeAllListeners('stats:update')
  },
  onPiStatusChange: (cb) => {
    ipcRenderer.on('pi:status', (_, data) => cb(data))
    return () => ipcRenderer.removeAllListeners('pi:status')
  }
})
