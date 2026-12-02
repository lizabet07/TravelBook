
import { refresh, getProfile } from './auth'

let pendingRefresh = null

export function withAuthLock(action) {
  if (navigator.locks) {
    return navigator.locks.request('travelbook-auth', action)
  }

  return action()
}

export function restoreSession() {
  if (!pendingRefresh) {
    pendingRefresh = withAuthLock(async () => {
      try {
        const tokens = await refresh()
        const profile = await getProfile(tokens.access_token)

        return {
          accessToken: tokens.access_token,
          profile
        }
      } catch (error) {
        if (error.status === 401) {
          return null
        }

        throw error
      }
    }).finally(() => {
      pendingRefresh = null
    })
  }

  return pendingRefresh
}
