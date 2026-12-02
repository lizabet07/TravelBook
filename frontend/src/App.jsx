
import { useState, useEffect } from 'react'
import {
  BrowserRouter,
  Routes,
  Route,
  Outlet
} from 'react-router-dom'

import TravelWheel from './pages/TravelWheel'
import Trips from './pages/Trips'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import Register from './pages/Register'
import Login from './pages/Login'
import Profile from './pages/Profile'

import { login, getProfile, logout } from './api/auth'
import { restoreSession, withAuthLock } from './api/session'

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

function App() {
  const [session, setSession] = useState(null)
  const [checking, setChecking] = useState(true)
  const [sessionError, setSessionError] = useState(false)

  useEffect(() => {
    let active = true

    restoreSession()
      .then(result => {
        if (active) {
          setSession(result)
        }
      })
      .catch(() => {
        if (active) {
          setSessionError(true)
        }
      })
      .finally(() => {
        if (active) {
          setChecking(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  async function handleLogin(data) {
    const result = await withAuthLock(async () => {
      const tokens = await login(data)
      const profile = await getProfile(tokens.access_token)

      return {
        accessToken: tokens.access_token,
        profile
      }
    })

    setSession(result)
  }

  async function handleLogout() {
    await withAuthLock(() => logout())
    setSession(null)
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
        <p>Проверь подключение к серверу</p>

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
      <Routes>

        <Route path="/register" element={<Register />} />

        <Route
          path="/login"
          element={<Login onLogin={handleLogin} />}
        />

        <Route element={<MainLayout />}>

          <Route path="/" element={<Dashboard />} />

          <Route path="/trips" element={
            <Trips token={session?.accessToken} />
          } />

          <Route path="/places" element={
            <Placeholder title="Каталог мест" />
          } />

          <Route path="/favorites" element={
            <Placeholder title="Избранное" />
          } />

          <Route path="/calendar" element={
            <Placeholder title="Календарь" />
          } />

          <Route path="/budget" element={
            <Placeholder title="Бюджет" />
          } />

          <Route path="/wheel" element={
            <TravelWheel />
          } />

          <Route path="/statistics" element={
            <Placeholder title="Статистика" />
          } />

          <Route path="/profile" element={
            <Profile
              profile={session?.profile}
              onLogout={handleLogout}
            />
          } />

          <Route path="/settings" element={
            <Placeholder title="Настройки" />
          } />

        </Route>

      </Routes>
    </BrowserRouter>
  )
}

export default App
