
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Plane, Eye, EyeOff } from 'lucide-react'

function Login({ onLogin }) {
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      await onLogin({
        email: email.trim(),
        password
      })

      navigate('/profile', { replace: true })
    } catch (err) {
      if (err.status === 401) {
        setError('Неверная почта или пароль')
      } else if (err.status === 429) {
        setError(
          `Слишком много попыток. Повтори вход позже.${
            err.retryAfter ? ` Через ${err.retryAfter} сек.` : ''
          }`
        )
      } else {
        setError('Не удалось войти. Проверь подключение к серверу')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-container">

        <div className="auth-content">

          <Link to="/" className="auth-logo">
            <Plane size={28} />
            TravelBook
          </Link>

          <div className="auth-heading">
            <h1>С возвращением!</h1>
            <p>Продолжи историю своих путешествий.</p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit}>

            <label>
              Электронная почта
              <input
                type="email"
                placeholder="example@mail.ru"
                value={email}
                onChange={e => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </label>

            <label>
              Пароль

              <div className="password-field">
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Введи пароль"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />

                <button
                  type="button"
                  aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword
                    ? <EyeOff size={19} />
                    : <Eye size={19} />}
                </button>
              </div>
            </label>

            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}

            <button
              className="auth-submit"
              type="submit"
              disabled={loading}
            >
              {loading ? 'Выполняется вход...' : 'Войти'}
            </button>

          </form>

          <p className="auth-switch">
            Нет аккаунта?{' '}
            <Link to="/register">
              Зарегистрироваться
            </Link>
          </p>

        </div>

        <div className="auth-picture">
          <div>
            <h2>Мир ждёт<br />новых открытий.</h2>
            <p>Твоё следующее приключение уже близко.</p>
          </div>
        </div>

      </div>
    </div>
  )
}

export default Login
