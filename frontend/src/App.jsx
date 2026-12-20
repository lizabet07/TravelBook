
import { lazy, Suspense, useState, useEffect } from 'react'
import {
  BrowserRouter,
  Routes,
  Route,
  Outlet,
  useNavigate,
  useLocation
} from 'react-router-dom'

import Sidebar from './components/Sidebar'
import {
  getSession,
  subscribeSession,
  restoreSession,
  refreshIfNeeded,
  signIn,
  signOut,
  REFRESH_MARGIN
} from './api/session'

import './App.css'

const TravelWheel = lazy(() => import('./pages/TravelWheel'))
const Trips = lazy(() => import('./pages/Trips'))
const TripDetails = lazy(() => import('./pages/TripDetails'))
const Calendar = lazy(() => import('./pages/Calendar'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Catalog = lazy(() => import('./pages/Catalog'))
const Register = lazy(() => import('./pages/Register'))
const Login = lazy(() => import('./pages/Login'))
const Profile = lazy(() => import('./pages/Profile'))
const Invite = lazy(() => import('./pages/Invite'))
const Statistics = lazy(() => import('./pages/Statistics'))
const Budget = lazy(() => import('./pages/Budget'))
const Settings = lazy(() => import('./pages/Settings'))
const Favorites = lazy(() => import('./pages/Favorites'))
const AdminPanel = lazy(() => import('./pages/AdminPanel'))

function MainLayout({ preferences, isAdmin }) {
  const layoutClass = [
    'app-layout',
    preferences.compact ? 'is-compact' : '',
    preferences.reduceMotion ? 'reduce-motion' : ''
  ].filter(Boolean).join(' ')

  return (
    <div className={layoutClass}>
      <Sidebar isAdmin={isAdmin} />

      <main className="main-content">
        <Outlet />
      </main>
    </div>
  )
}

function SessionRedirect({ expired, onHandled }) {
  const navigate = useNavigate()

  useEffect(() => {
    if (expired) {
      navigate('/login', { replace: true })
      onHandled(false)
    }
  }, [expired, navigate, onHandled])

  return null
}

function InviteRedirect({ token, inviteToken }) {
  const navigate = useNavigate()
  const location = useLocation()

  useEffect(() => {
    if (
      token &&
      inviteToken &&
      location.pathname !== '/invite'
    ) {
      navigate('/invite', { replace: true })
    }
  }, [token, inviteToken, location.pathname, navigate])

  return null
}

function App() {
  const [preferences, setPreferences] = useState(() => {
    try {
      const saved = JSON.parse(
        localStorage.getItem('travelbook-preferences')
      )

      return {
        compact: saved?.compact === true,
        reduceMotion: saved?.reduceMotion === true
      }
    } catch {
      return {
        compact: false,
        reduceMotion: false
      }
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(
        'travelbook-preferences',
        JSON.stringify(preferences)
      )
    } catch {
      // Настройки останутся в памяти приложения
    }
  }, [preferences])
  const [session, setSession] = useState(getSession)
  const [checking, setChecking] = useState(true)
  const [sessionError, setSessionError] = useState('')
  const [expired, setExpired] = useState(false)
  const [inviteToken, setInviteToken] = useState(() => {
    if (window.location.pathname !== '/invite') {
      return ''
    }

    return new URLSearchParams(
      window.location.hash.slice(1)
    ).get('token') || ''
  })

  useEffect(() => {
    function captureInvitation() {
      if (window.location.pathname !== '/invite') {
        return
      }

      const value = new URLSearchParams(
        window.location.hash.slice(1)
      ).get('token')

      if (value) {
        setInviteToken(value)

        window.history.replaceState(
          window.history.state,
          '',
          window.location.pathname +
          window.location.search
        )
      }
    }

    captureInvitation()

    window.addEventListener(
      'hashchange',
      captureInvitation
    )

    return () => {
      window.removeEventListener(
        'hashchange',
        captureInvitation
      )
    }
  }, [])

  // Восстановление сессии

  useEffect(() => {
    let active = true

    const unsubscribe = subscribeSession((next, reason) => {
      if (!active) return

      setSession(next)

      if (reason === 'expired') {
        setExpired(true)
      } else if (
        reason === 'login' ||
        reason === 'logout'
      ) {
        setExpired(false)
      }
    })

    restoreSession()
      .then(result => {
        if (active) {
          setSession(result)
        }
      })
      .catch(error => {
        if (active) {
          setSessionError(
            error.message || 'Ошибка подключения'
          )
        }
      })
      .finally(() => {
        if (active) {
          setChecking(false)
        }
      })

    return () => {
      active = false
      unsubscribe()
    }
  }, [])

  // Автоматическое обновление токена

  useEffect(() => {
    if (!session) return

    let active = true
    let running = false
    let timer

    function schedule(delay) {
      if (!active) return

      window.clearTimeout(timer)

      timer = window.setTimeout(
        checkToken,
        Math.max(0, delay)
      )
    }

    async function checkToken() {
      if (!active || running) return

      window.clearTimeout(timer)

      const current = getSession()

      if (!current) return

      const remaining =
        current.expiresAt -
        Date.now() -
        REFRESH_MARGIN

      if (remaining > 0) {
        schedule(remaining)
        return
      }

      running = true

      try {
        const next = await refreshIfNeeded()

        if (active && next) {
          schedule(
            Math.max(
              1000,
              next.expiresAt -
              Date.now() -
              REFRESH_MARGIN
            )
          )
        }
      } catch {
        if (active) {
          schedule(30_000)
        }
      } finally {
        running = false
      }
    }

    function handleVisibility() {
      if (document.visibilityState === 'visible') {
        checkToken()
      }
    }

    schedule(
      session.expiresAt -
      Date.now() -
      REFRESH_MARGIN
    )

    window.addEventListener('focus', checkToken)

    document.addEventListener(
      'visibilitychange',
      handleVisibility
    )

    return () => {
      active = false

      window.clearTimeout(timer)

      window.removeEventListener(
        'focus',
        checkToken
      )

      document.removeEventListener(
        'visibilitychange',
        handleVisibility
      )
    }
  }, [session])

  async function handleLogin(data) {
    await signIn(data)
  }

  async function handleLogout() {
    await signOut()
  }

  if (checking) {
    return (
      <div className="loading-page">
        <div className="loading-spinner"></div>
        <h2>TravelBook</h2>
        <p>Загружаем приложение...</p>
      </div>
    )
  }

  if (sessionError) {
    return (
      <div className="loading-page">
        <h2>Не удалось проверить сессию</h2>
        <p>{sessionError}</p>

        <button
          className="primary-button"
          onClick={() => window.location.reload()}
        >
          Повторить
        </button>
      </div>
    )
  }

  return (
    <BrowserRouter>

      <InviteRedirect
        token={session?.accessToken}
        inviteToken={inviteToken}
      />

      <SessionRedirect
        expired={expired}
        onHandled={setExpired}
      />

      <Suspense fallback={<div className="loading-page" role="status"><div className="loading-spinner" /></div>}>
      <Routes>

        <Route
          path="/invite"
          element={
            <Invite
              token={session?.accessToken}
              inviteToken={inviteToken}
              onClear={() => setInviteToken('')}
            />
          }
        />

        <Route
          path="/register"
          element={<Register />}
        />

        <Route
          path="/login"
          element={<Login onLogin={handleLogin} />}
        />

        <Route
          element={
            <MainLayout
              key={session?.profile?.id ?? 'guest'}
              preferences={preferences}
              isAdmin={session?.profile?.role === 'admin'}
            />
          }
        >

          <Route
            path="/"
            element={
              <Dashboard
                key={session?.profile?.id || 'guest'}
                token={session?.accessToken}
                profile={session?.profile}
              />
            }
          />

          <Route
            path="/trips"
            element={
              <Trips token={session?.accessToken} />
            }
          />

          <Route
            path="/trips/:id"
            element={
              <TripDetails token={session?.accessToken} />
            }
          />

          <Route
            path="/calendar"
            element={
              <Calendar token={session?.accessToken} />
            }
          />

          <Route
            path="/places"
            element={
              <Catalog
                key={session?.profile?.id || 'guest'}
                token={session?.accessToken}
                profile={session?.profile}
              />
            }
          />

          <Route
            path="/favorites"
            element={
              <Favorites
                key={session?.profile?.id || 'guest'}
                token={session?.accessToken}
              />
            }
          />

          <Route
            path="/budget"
            element={
              <Budget
                key={session?.profile?.id || 'guest'}
                token={session?.accessToken}
              />
            }
          />

          <Route
            path="/wheel"
            element={
              <TravelWheel
                key={session?.profile?.id || 'guest'}
                token={session?.accessToken}
              />
            }
          />

          <Route
            path="/statistics"
            element={
              <Statistics token={session?.accessToken} />
            }
          />

          <Route
            path="/admin"
            element={session?.profile?.role === 'admin' && session.accessToken ? (
              <AdminPanel token={session.accessToken} profile={session.profile} />
            ) : (
              <section className="page-header">
                <div>
                  <h1>Доступ ограничен</h1>
                  <p>Панель доступна администраторам TravelBook.</p>
                </div>
              </section>
            )}
          />

          <Route
            path="/profile"
            element={
              <Profile
                profile={session?.profile}
                onLogout={handleLogout}
                token={session?.accessToken}
              />
            }
          />

          <Route
            path="/settings"
            element={
              <Settings
                profile={session?.profile}
                preferences={preferences}
                onChangePreferences={setPreferences}
              />
            }
          />

        </Route>

      </Routes>
      </Suspense>

    </BrowserRouter>
  )
}

export default App
