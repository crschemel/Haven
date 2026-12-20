import { app, BrowserWindow, shell } from 'electron'
import { join } from 'path'
import { electronApp, optimizer, is } from '@electron-toolkit/utils'
import { getWindowBounds, saveWindowBounds } from './store.js'
import { initDatabase } from './database.js'
import { createAuthProvider } from './auth/index.js'
import { setWindow, setAlertDispatcher, startStreamProxy, loadCamerasFromDb } from './camera-manager.js'
import { registerAllHandlers } from './ipc/index.js'
import * as alertDispatcher from './alerts/alert-dispatcher.js'
import { startApiServer } from './api-server.js'

function createWindow() {
  const { width, height } = getWindowBounds()

  const win = new BrowserWindow({
    title: 'Haven',
    width,
    height,
    minWidth: 900,
    minHeight: 600,
    backgroundColor: '#0f1117',
    titleBarStyle: 'hiddenInset',
    webPreferences: {
      preload: join(__dirname, '../preload/preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      webSecurity: true
    }
  })

  setWindow(win)
  alertDispatcher.setWindow(win)

  // Save window size on close
  win.on('close', () => {
    const [width, height] = win.getSize()
    saveWindowBounds({ width, height })
  })

  // Open external links in browser, not Electron
  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url)
    return { action: 'deny' }
  })

  if (is.dev && process.env['ELECTRON_RENDERER_URL']) {
    win.loadURL(process.env['ELECTRON_RENDERER_URL'])
    win.webContents.openDevTools({ mode: 'bottom' })
  } else {
    win.loadFile(join(__dirname, '../renderer/index.html'))
  }
}

app.whenReady().then(async () => {
  electronApp.setAppUserModelId('com.haven.desktop')

  app.on('browser-window-created', (_, window) => {
    optimizer.watchWindowShortcuts(window)
  })

  // Initialize database before anything else
  await initDatabase()

  // Create auth provider
  const authProvider = createAuthProvider('local')

  // Wire up alert dispatcher to camera manager
  setAlertDispatcher(alertDispatcher)

  // Register all IPC handlers
  registerAllHandlers(authProvider)

  // Start stream proxy
  startStreamProxy()

  // Create window
  createWindow()

  // Load cameras from SQLite and start polling
  loadCamerasFromDb()

  // Start external API server
  startApiServer()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})
