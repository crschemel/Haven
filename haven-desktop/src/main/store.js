import Store from 'electron-store'

const store = new Store({
  name: 'haven-config',
  defaults: {
    pis: [],          // [{ id, name, ip, port }]
    windowBounds: { width: 1280, height: 800 }
  }
})

export function getPis() {
  return store.get('pis')
}

export function savePis(pis) {
  store.set('pis', pis)
}

export function getWindowBounds() {
  return store.get('windowBounds')
}

export function saveWindowBounds(bounds) {
  store.set('windowBounds', bounds)
}
