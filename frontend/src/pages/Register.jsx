
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Plane, Eye, EyeOff, CheckCircle } from 'lucide-react'
import { register } from '../api/auth'

function Register() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [success, setSuccess] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    if (password.length < 8 || password.length > 128) {
      setError('Пароль должен содержать от 8 до 128 символов')
      return
    }

    if (password !== confirmPassword) {
      setError('Пароли не совпадают')
      return
    }

    setLoading(true)

    try {
      await register({
        display_name: name.trim(),
        email: email.trim(),
        password
      })

      setSuccess(true)
      setPassword('')
      setConfirmPassword('')
    } catch (err) {
      if (err.status === 409) {
        setError('Пользователь с такой почтой уже существует')
      } else if (err.status === 422) {
        setError('Проверь правильность введённых данных')
      } else if (err.status === 429) {
        setError(
          `Слишком много попыток. Попробуй позже. ${
            err.retryAfter ? `Подожди ${err.retryAfter} сек.` : ''
          }`
        )
      } else {
        setError('Не удалось зарегистрироваться. Проверь подключение к серверу')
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

          {success ? (
            <div className="auth-success">
              <CheckCircle size={55} />
              <h1>Аккаунт создан!</h1>
              <p>Регистрация прошла успешно.</p>

              <Link to="/login" className="auth-submit">
                Войти в аккаунт
              </Link>
            </div>
          ) : (
            <>
              <div className="auth-heading">
                <h1>Начни своё путешествие</h1>
                <p>Создай аккаунт и открой для себя мир.</p>
              </div>

              <form className="auth-form" onSubmit={handleSubmit}>

                <label>
                  Имя
                  <input
                    type="text"
                    placeholder="Как тебя зовут?"
                    value={name}
                    onChange={e => setName(e.target.value)}
                    autoComplete="name"
                    required
                  />
                </label>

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
                      placeholder="Минимум 8 символов"
                      value={password}
                      onChange={e => setPassword(e.target.value)}
                      autoComplete="new-password"
                      minLength={8}
                      maxLength={128}
                      required
                    />

                    <button
                      type="button"
                      aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
                      onClick={() => setShowPassword(!showPassword)}
                    >
                      {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                    </button>
                  </div>
                </label>

                <label>
                  Повтори пароль
                  <input
                    type="password"
                    placeholder="Повтори свой пароль"
                    value={confirmPassword}
                    onChange={e => setConfirmPassword(e.target.value)}
                    autoComplete="new-password"
                    required
                  />
                </label>

                {error && (
                  <div className="auth-error" role="alert">{error}</div>
                )}

                <button
                  className="auth-submit"
                  type="submit"
                  disabled={loading}
                >
                  {loading ? 'Создаём аккаунт...' : 'Создать аккаунт'}
                </button>

              </form>
            </>
          )}

        </div>

        <div className="auth-picture">
          <div>
            <h2>Мир ближе,<br />чем кажется.</h2>
            <p>Каждое путешествие начинается с первого шага.</p>
          </div>
        </div>

      </div>
    </div>
  )
}

export default Register
