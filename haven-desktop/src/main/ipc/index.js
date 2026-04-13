/**
 * IPC handler registration — wires up all domain handler modules.
 */

import { registerAuthHandlers } from './auth-handlers.js'
import { registerSiteHandlers } from './site-handlers.js'
import { registerCameraHandlers } from './camera-handlers.js'
import { registerViolationHandlers } from './violation-handlers.js'
import { registerAlertHandlers } from './alert-handlers.js'
import { registerUserHandlers } from './user-handlers.js'
import { registerApiKeyHandlers } from './apikey-handlers.js'
import { registerStatsHandlers } from './stats-handlers.js'
import { registerServiceHandlers } from './service-handlers.js'

export function registerAllHandlers(authProvider, cameraManager) {
  registerAuthHandlers(authProvider)
  registerSiteHandlers(authProvider)
  registerCameraHandlers(authProvider, cameraManager)
  registerViolationHandlers(authProvider)
  registerAlertHandlers(authProvider)
  registerUserHandlers(authProvider)
  registerApiKeyHandlers(authProvider)
  registerStatsHandlers(authProvider, cameraManager)
  registerServiceHandlers(authProvider, cameraManager)
}
