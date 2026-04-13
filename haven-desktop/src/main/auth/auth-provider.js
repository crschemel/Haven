/**
 * AuthProvider — base interface / documentation of the auth contract.
 *
 * All auth providers must implement these methods. The local provider
 * uses SQLite; a future SSO provider would delegate to an external IdP.
 *
 * Methods:
 *   login(email, password)          → { user, token } | throws
 *   validateSession(token)          → user | null
 *   logout(token)                   → void
 *   createUser({ orgId, email, displayName, password, role }) → user
 *   setup({ orgName, adminEmail, adminName, adminPassword })  → { user, token }
 *   isSetup()                       → boolean
 */

export class AuthProvider {
  async login(/* email, password */) {
    throw new Error('Not implemented')
  }

  async validateSession(/* token */) {
    throw new Error('Not implemented')
  }

  async logout(/* token */) {
    throw new Error('Not implemented')
  }

  async createUser(/* { orgId, email, displayName, password, role } */) {
    throw new Error('Not implemented')
  }

  async setup(/* { orgName, adminEmail, adminName, adminPassword } */) {
    throw new Error('Not implemented')
  }

  isSetup() {
    throw new Error('Not implemented')
  }
}
