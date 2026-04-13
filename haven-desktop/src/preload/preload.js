import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('haven', {
  auth: {
    login: (email, password) => ipcRenderer.invoke('auth:login', { email, password }),
    logout: () => ipcRenderer.invoke('auth:logout'),
    getSession: () => ipcRenderer.invoke('auth:getSession'),
    setup: (data) => ipcRenderer.invoke('auth:setup', data),
    isSetup: () => ipcRenderer.invoke('auth:isSetup'),
  },
  sites: {
    list: () => ipcRenderer.invoke('sites:list'),
    get: (id) => ipcRenderer.invoke('sites:get', id),
    create: (data) => ipcRenderer.invoke('sites:create', data),
    update: (id, data) => ipcRenderer.invoke('sites:update', id, data),
    delete: (id) => ipcRenderer.invoke('sites:delete', id),
  },
  cameras: {
    list: () => ipcRenderer.invoke('cameras:list'),
    listBySite: (siteId) => ipcRenderer.invoke('cameras:listBySite', siteId),
    get: (id) => ipcRenderer.invoke('cameras:get', id),
    create: (data) => ipcRenderer.invoke('cameras:create', data),
    update: (id, data) => ipcRenderer.invoke('cameras:update', id, data),
    delete: (id) => ipcRenderer.invoke('cameras:delete', id),
    test: (ip, port) => ipcRenderer.invoke('cameras:test', { ip, port }),
    getStreamUrl: (id) => ipcRenderer.invoke('cameras:getStreamUrl', id),
  },
  violations: {
    list: (opts) => ipcRenderer.invoke('violations:list', opts),
    acknowledge: (id) => ipcRenderer.invoke('violations:acknowledge', id),
  },
  alertRules: {
    list: () => ipcRenderer.invoke('alertRules:list'),
    listBySite: (siteId) => ipcRenderer.invoke('alertRules:listBySite', siteId),
    create: (data) => ipcRenderer.invoke('alertRules:create', data),
    update: (id, data) => ipcRenderer.invoke('alertRules:update', id, data),
    delete: (id) => ipcRenderer.invoke('alertRules:delete', id),
    test: (id) => ipcRenderer.invoke('alertRules:test', id),
  },
  users: {
    list: () => ipcRenderer.invoke('users:list'),
    create: (data) => ipcRenderer.invoke('users:create', data),
    update: (id, data) => ipcRenderer.invoke('users:update', id, data),
    delete: (id) => ipcRenderer.invoke('users:delete', id),
  },
  apiKeys: {
    list: () => ipcRenderer.invoke('apiKeys:list'),
    create: (data) => ipcRenderer.invoke('apiKeys:create', data),
    revoke: (id) => ipcRenderer.invoke('apiKeys:revoke', id),
  },
  stats: {
    camera: (id) => ipcRenderer.invoke('stats:camera', id),
    site: (siteId) => ipcRenderer.invoke('stats:site', siteId),
    allSites: () => ipcRenderer.invoke('stats:allSites'),
  },
  service: {
    action: (cameraId, action) => ipcRenderer.invoke('service:action', { cameraId, action }),
  },
  on: {
    violationsNew: (cb) => { ipcRenderer.on('violations:new', (_, d) => cb(d)); return () => ipcRenderer.removeAllListeners('violations:new') },
    statsUpdate: (cb) => { ipcRenderer.on('stats:update', (_, d) => cb(d)); return () => ipcRenderer.removeAllListeners('stats:update') },
    cameraStatus: (cb) => { ipcRenderer.on('camera:status', (_, d) => cb(d)); return () => ipcRenderer.removeAllListeners('camera:status') },
    alertFired: (cb) => { ipcRenderer.on('alert:fired', (_, d) => cb(d)); return () => ipcRenderer.removeAllListeners('alert:fired') },
  },
})
