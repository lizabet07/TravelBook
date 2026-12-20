import { useState, useEffect } from 'react'
import { Plane, CalendarDays, RefreshCw } from 'lucide-react'
import { request } from '../api/client'

import './TripCountdown.css'

function TripCountdown({ token, tripId, status, startDate }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!token || !tripId || status !== 'planned' || !startDate) {
      return
    }

    let active = true

    const timezone =
      Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

    const params = new URLSearchParams({ timezone })

    request(`/trips/${tripId}/countdown?${params}`, {
      token
    })
      .then(result => {
        if (active) {
          setData(result)
          setError('')
        }
      })
      .catch(err => {
        if (active) {
          setError(
            err.status === 404 || err.status === 405
              ? 'Обратный отсчёт пока недоступен.'
              : err.message || 'Не удалось загрузить данные'
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, tripId, status, startDate, reload])

  if (!token || status !== 'planned' || !startDate) {
    return null
  }

  if (!loading && !error && data?.days_left == null) {
    return null
  }

  function getDayWord(days) {
    const lastTwo = Math.abs(days) % 100
    const last = Math.abs(days) % 10

    if (lastTwo >= 11 && lastTwo <= 14) return 'дней'
    if (last === 1) return 'день'
    if (last >= 2 && last <= 4) return 'дня'

    return 'дней'
  }

  return (
    <section className="trip-countdown">

      <div className="countdown-content">

        <span className="countdown-label">
          <Plane size={17} />
          Навстречу приключениям
        </span>

        {loading ? (
          <p>Загружаем обратный отсчёт...</p>
        ) : error ? (
          <>
            <p>{error}</p>

            <button
              type="button"
              className="countdown-retry"
              onClick={() => {
                setLoading(true)
                setReload(prev => prev + 1)
              }}
            >
              <RefreshCw size={15} />
              Повторить
            </button>
          </>
        ) : data.days_left > 0 ? (
          <>
            <h2>До путешествия осталось</h2>

            <div className="countdown-number">
              {data.days_left}

              <span>
                {getDayWord(data.days_left)}
              </span>
            </div>

            <p>
              Совсем скоро тебя ждут новые впечатления!
            </p>
          </>
        ) : (
          <h2>Дата начала путешествия наступила!</h2>
        )}

        <div className="countdown-date">
          <CalendarDays size={18} />

          {new Date(`${startDate}T00:00:00`)
            .toLocaleDateString('ru-RU', {
              day: 'numeric',
              month: 'long',
              year: 'numeric'
            })}
        </div>

      </div>

      <Plane
        className="countdown-decoration"
        size={125}
        strokeWidth={0.8}
      />

    </section>
  )
}

export default TripCountdown