
import { useState, useEffect } from 'react'
import {
  BrowserRouter,
  Routes,
  Route,
  Outlet,
  useNavigate
} from 'react-router-dom'

import TravelWheel from './pages/TravelWheel'
import Trips from './pages/Trips'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import Register from './pages/Register'
import Login from './pages/Login'
import Profile from './pages/Profile'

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

function Placeholder({ title }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        <p>Раздел находится в разработке</p>
      </div>
    </div>
  )
}

function MainLayout() {
  return (
    <div className="app-layout">
      <Sidebar />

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

function App() {
  const [session, setSession] = useState(getSession)
  const [checking, setChecking] = useState(true)
  const [sessionError, setSessionError] = useState('')
  const [expired, setExpired] = useState(false)

  // Восстановление сессии при запуске сайта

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
        // При временной ошибке сети повторяем проверку
        // через 30 секунд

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

  // Вход в аккаунт

  async function handleLogin(data) {
    await signIn(data)
  }

  // Выход из аккаунта

  async function handleLogout() {
    await signOut()
  }

  // Экран загрузки

  if (checking) {
    return (
      <div className="loading-page">
        <div className="loading-spinner"></div>

        <h2>TravelBook</h2>

        <p>Загружаем приложение...</p>
      </div>
    )
  }

  // Ошибка подключения к серверу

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

      <SessionRedirect
        expired={expired}
        onHandled={setExpired}
      />

      <Routes>

        <Route
          path="/register"
          element={<Register />}
        />

        <Route
          path="/login"
          element={<Login onLogin={handleLogin} />}
        />

        <Route element={<MainLayout />}>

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
            path="/places"
            element={
              <Placeholder title="Каталог мест" />
            }
          />

          <Route
            path="/favorites"
            element={
              <Placeholder title="Избранное" />
            }
          />

          <Route
            path="/calendar"
            element={
              <Placeholder title="Календарь" />
            }
          />

          <Route
            path="/budget"
            element={
              <Placeholder title="Бюджет" />
            }
          />

          <Route
            path="/wheel"
            element={<TravelWheel />}
          />

          <Route
            path="/statistics"
            element={
              <Placeholder title="Статистика" />
            }
          />

          <Route
            path="/profile"
            element={
              <Profile
                profile={session?.profile}
                onLogout={handleLogout}
              />
            }
          />

          <Route
            path="/settings"
            element={
              <Placeholder title="Настройки" />
            }
          />

        </Route>

      </Routes>

    </BrowserRouter>
  )
}
export default App
