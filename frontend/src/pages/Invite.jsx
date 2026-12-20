
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import {
  Plane,
  Users,
  Check,
  LogIn,
  AlertCircle,
  ArrowLeft
} from 'lucide-react'

import {
  acceptTripInvitation
} from '../api/invitations'

import './Invite.css'

function Invite({ token, inviteToken, onClear }) {
  const navigate = useNavigate()

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleAccept() {
    if (!token || !inviteToken || loading) return

    setLoading(true)
    setError('')

    try {
      const result = await acceptTripInvitation(
        token,
        inviteToken
      )

      onClear()

      navigate(`/trips/${result.trip_id}`, {
        replace: true
      })

    } catch (err) {
      if (err.status === 404) {
        setError(
          'Приглашение недействительно, уже использовано или срок его действия истёк.'
        )
      } else if (err.status === 401) {
        setError('Необходимо снова войти в аккаунт.')
      } else if (err.status === 429) {
        setError(
          'Слишком много попыток. Попробуй немного позже.'
        )
      } else {
        setError(
          err.message ||
          'Не удалось принять приглашение.'
        )
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="invite-page">

      <div className="invite-card">

        <div className="invite-brand">
          <Plane size={27} />
          TravelBook
        </div>

        <div className="invite-icon">
          {inviteToken
            ? <Users size={42} />
            : <AlertCircle size={42} />}
        </div>

        <h1>
          {inviteToken
            ? 'Тебя пригласили в путешествие!'
            : 'Приглашение не найдено'}
        </h1>

        <p className="invite-description">
          {inviteToken
            ? 'Новые места, яркие впечатления и незабываемые приключения. Присоединяйся к совместному путешествию!'
            : 'Открой исходную ссылку, которую тебе отправил друг.'}
        </p>

        {error && (
          <div className="invite-error" role="alert">
            <AlertCircle size={20} />
            <span>{error}</span>
          </div>
        )}

        {inviteToken && (
          <div className="invite-benefits">

            <div>
              <Check size={18} />
              Просматривай информацию о поездке
            </div>

            <div>
              <Check size={18} />
              Изучай города и места путешествия
            </div>

            <div>
              <Check size={18} />
              Планируй поездку согласно своей роли
            </div>

          </div>
        )}

        {inviteToken && (
          token ? (
            <button
              type="button"
              className="invite-button"
              onClick={handleAccept}
              disabled={loading}
            >
              <Check size={20} />

              {loading
                ? 'Принимаем приглашение...'
                : 'Принять приглашение'}
            </button>
          ) : (
            <>
              <p className="invite-login-note">
                Чтобы принять приглашение,
                войди в свой аккаунт.
              </p>

              <Link
                to="/login"
                className="invite-button"
              >
                <LogIn size={19} />
                Войти в аккаунт
              </Link>

              <Link
                to="/register"
                className="invite-register"
              >
                Нет аккаунта? Зарегистрироваться
              </Link>
            </>
          )
        )}

        <Link
          to="/"
          className="invite-back"
          onClick={onClear}
        >
          <ArrowLeft size={17} />
          На главную
        </Link>

      </div>

      <p className="invite-footer">
        TravelBook — твоя история путешествий
      </p>

    </div>
  )
}

export default Invite
