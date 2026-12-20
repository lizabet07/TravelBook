
import { login, refresh, logout } from './auth'
import { request, setAuthRecovery } from './client'

export const REFRESH_MARGIN = 60_000
const SESSION_HINT = 'travelbook-session-hint'
const legacySessionPossible = (() => {
  try {
    return localStorage.getItem('travelbook-preferences') !== null
  } catch {
    return true
  }
})()

let session = null
let pendingRefresh = null
let generation = 0

const listeners = new Set()
const issuedTokens = new Set()

// This flag only controls whether to try refresh. The HttpOnly cookie and API
// remain the authority for authentication.
function shouldRestoreSession() {
  try {
    const hint = localStorage.getItem(SESSION_HINT)
    return hint === null ? legacySessionPossible : hint === 'present'
  } catch {
    return true
  }
}

function setSessionHint(present) {
  try {
    localStorage.setItem(SESSION_HINT, present ? 'present' : 'absent')
  } catch {
    // Continue using the server cookie when storage is unavailable.
  }
}

export function getSession() {
  return session
}

export function subscribeSession(listener) {
  listeners.add(listener)

  return () => {
    listeners.delete(listener)
  }
}

function publish(next, reason) {
  session = next

  if (next) {
    issuedTokens.add(next.accessToken)
  } else {
    issuedTokens.clear()
  }

  listeners.forEach(listener => listener(next, reason))
}

function clearSession(reason) {
  generation += 1
  publish(null, reason)
}

export function withAuthLock(action) {
  if (!navigator.locks) {
    return Promise.reject(
      new Error('Нужен браузер с поддержкой Web Locks API')
    )
  }

  return navigator.locks.request('travelbook-auth', action)
}

async function makeSession(tokens) {
  const expiresAt = Date.now() + tokens.expires_in * 1000

  const profile = await request('/users/me', {
    token: tokens.access_token,
    retryAuth: false
  })

  return {
    accessToken: tokens.access_token,
    profile,
    expiresAt
  }
}

export function restoreSession() {
  if (pendingRefresh) return pendingRefresh
  if (!session && !shouldRestoreSession()) {
    setSessionHint(false)
    return Promise.resolve(null)
  }

  const expectedGeneration = generation

  pendingRefresh = withAuthLock(async () => {
    if (expectedGeneration !== generation) return null

    const previous = session

    try {
      const tokens = await refresh()
      setSessionHint(true)
      const next = await makeSession(tokens)

      if (
        previous &&
        previous.profile.id !== next.profile.id
      ) {
        clearSession('expired')
        return null
      }

      publish(next, 'refresh')

      return next
    } catch (error) {
      if (error.status === 401) {
        setSessionHint(false)
        clearSession(previous ? 'expired' : 'guest')
        return null
      }

      throw error
    }
  }).finally(() => {
    pendingRefresh = null
  })

  return pendingRefresh
}

export async function refreshIfNeeded() {
  if (!session) return null

  if (Date.now() < session.expiresAt - REFRESH_MARGIN) {
    return session
  }

  return restoreSession()
}

export function signIn(data) {
  return withAuthLock(async () => {
    const tokens = await login(data)
    setSessionHint(true)

    generation += 1
    issuedTokens.clear()

    try {
      const next = await makeSession(tokens)

      publish(next, 'login')

      return next
    } catch (error) {
      clearSession('guest')
      throw error
    }
  })
}

export function signOut() {
  return withAuthLock(async () => {
    await logout()
    setSessionHint(false)

    clearSession('logout')
  })
}

async function recoverAfter401(oldToken) {
  if (!session || !issuedTokens.has(oldToken)) {
    return null
  }

  const expectedGeneration = generation

  if (session.accessToken === oldToken) {
    await restoreSession()
  }

  if (
    expectedGeneration !== generation ||
    !session ||
    !issuedTokens.has(oldToken)
  ) {
    return null
  }

  return session.accessToken
}

setAuthRecovery(recoverAfter401)
