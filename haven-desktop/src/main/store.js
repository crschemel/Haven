import Store from 'electron-store'

const store = new Store({
  name: 'haven-config',
  defaults: {
    windowBounds: { width: 1280, height: 800 },
    sessionToken: null
  }
})

export function getWindowBounds() {
  return store.get('windowBounds')
}

export function saveWindowBounds(bounds) {
  store.set('windowBounds', bounds)
}

export function getSessionToken() {
  return store.get('sessionToken')
}

export function saveSessionToken(token) {
  store.set('sessionToken', token)
}

export function clearSessionToken() {
  store.delete('sessionToken')
}
