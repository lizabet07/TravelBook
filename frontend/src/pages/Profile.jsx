
import { UserRound, Mail, Shield, LogOut } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useState } from 'react'
import WorldMap from '../components/WorldMap'

function Profile({ profile, onLogout, token }) {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleLogout() {
    setLoading(true)
    setError('')

    try {
      await onLogout()
    } catch {
      setError('Не удалось выйти. Попробуй ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  if (!profile) {
    return (
      <div className="profile-guest">
        <UserRound size={55} />
        <h1>Личный кабинет</h1>
        <p>Войди в аккаунт, чтобы сохранять путешествия.</p>

        <Link to="/login" className="primary-button">
          Войти
        </Link>

        <Link to="/register" className="auth-switch">
          Создать аккаунт
        </Link>
      </div>
    )
  }

  return (
    <div className="profile-page">

      <div className="page-header">
        <div>
          <h1>Личный кабинет</h1>
          <p>Твой персональный уголок путешественника</p>
        </div>
      </div>

      <section className="profile-banner">
        <div className="profile-avatar">
          {profile.display_name.charAt(0).toUpperCase()}
        </div>

        <div>
          <h2>{profile.display_name}</h2>
          <p>Путешественник TravelBook</p>
        </div>
      </section>

      <section className="profile-details">
        <h2>Личная информация</h2>

        <div className="profile-info-row">
          <UserRound size={22} />
          <div>
            <span>Имя</span>
            <strong>{profile.display_name}</strong>
          </div>
        </div>

        <div className="profile-info-row">
          <Mail size={22} />
          <div>
            <span>Электронная почта</span>
            <strong>{profile.email}</strong>
          </div>
        </div>

        <div className="profile-info-row">
          <Shield size={22} />
          <div>
            <span>Тип аккаунта</span>
            <strong>
              {profile.role === 'admin'
                ? 'Администратор'
                : 'Пользователь'}
            </strong>
          </div>
        </div>

        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}

        <button
          className="logout-button"
          onClick={handleLogout}
          disabled={loading}
        >
          <LogOut size={19} />
          {loading ? 'Выходим...' : 'Выйти из аккаунта'}
        </button>

      </section>
      <WorldMap
        key={profile.id}
        token={token}
      />

    </div>
  )
}

export default Profile
