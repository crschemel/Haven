/**
 * Auth provider factory.
 *
 * Currently only 'local' (SQLite-backed) is implemented.
 * To add SSO, create an SsoAuthProvider and register it here:
 *
 *   case 'sso':
 *     return new SsoAuthProvider(config)
 */

import { LocalAuthProvider } from './local-auth-provider.js'

export function createAuthProvider(type = 'local') {
  switch (type) {
    case 'local':
      return new LocalAuthProvider()
    // case 'sso':
    //   return new SsoAuthProvider()
    default:
      throw new Error(`Unknown auth provider type: ${type}`)
  }
}
