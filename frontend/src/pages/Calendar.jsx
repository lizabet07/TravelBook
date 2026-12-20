
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import { getTrips } from '../api/trips'
import TravelCalendar from '../components/TravelCalendar'

function Calendar({ token }) {
  const [trips, setTrips] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true

    async function loadTrips() {
      if (!token) {
        setLoading(false)
        return
      }

      setLoading(true)
      setError(null)

      try {
        const allTrips = []
        const limit = 20
        let offset = 0
        let total = Infinity

        while (offset < total) {
          const response = await getTrips(token, {
            limit,
            offset
          })

          const items = response.items || []

          allTrips.push(...items)

          total = Number(
            response.total ?? allTrips.length
          )

          if (items.length === 0) break

          offset += items.length
        }

        if (active) {
          setTrips(allTrips)
        }

      } catch (err) {
        if (active) {
          setError(err)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadTrips()

    return () => {
      active = false
    }
  }, [token])

  if (!token) {
    return (
      <div className="trips-empty">
        <h2>Календарь путешествий</h2>
        <p>Войди в аккаунт, чтобы увидеть свои поездки.</p>

        <Link to="/login" className="primary-button">
          Войти
        </Link>
      </div>
    )
  }

  return (
    <div className="trips-page">

      <div className="page-header">
        <div>
          <h1>Календарь путешествий</h1>
          <p>Все твои поездки в одном календаре</p>
        </div>
      </div>

      {loading && (
        <div className="trips-empty">
          Загружаем путешествия...
        </div>
      )}

      {error && (
        <div className="trips-empty">
          <h2>Не удалось загрузить календарь</h2>

          <p>
            {error.status === 401
              ? 'Сессия истекла. Войди в аккаунт снова.'
              : error.message || 'Проверь подключение к серверу.'}
          </p>

          {error.status === 401 && (
            <Link to="/login" className="primary-button">
              Войти
            </Link>
          )}
        </div>
      )}

      {!loading && !error && (
        <TravelCalendar
          trips={trips}
          variant="page"
        />
      )}

    </div>
  )
}

export default Calendar
