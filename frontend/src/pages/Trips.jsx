
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  Luggage,
  Heart,
  CalendarDays,
  CircleCheck,
  Search,
  Wallet,
  Compass
} from 'lucide-react'

import { getTrips } from '../api/trips'
import TripForm from '../components/TripForm'
import './Trips.css'

const statuses = {
  wishlist: 'Хочу посетить',
  planned: 'Запланировано',
  visited: 'Посещено'
}

const filters = [
  { value: '', label: 'Все' },
  { value: 'wishlist', label: 'Хочу посетить' },
  { value: 'planned', label: 'Запланировано' },
  { value: 'visited', label: 'Посещено' }
]

function formatDate(date) {
  if (!date) return 'Дата не указана'

  return new Date(date + 'T00:00:00')
    .toLocaleDateString('ru-RU')
}

function Trips({ token }) {
  const [showForm, setShowForm] = useState(false)
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [response, setResponse] = useState(null)
  const [error, setError] = useState(null)

  const limit = 20

  useEffect(() => {
    if (!token) return

    let active = true

    getTrips(token, {
      status,
      q: query,
      limit,
      offset
    })
      .then(data => {
        if (active) {
          setResponse(data)
          setError(null)
        }
      })
      .catch(err => {
        if (active) {
          setError(err)
        }
      })

    return () => {
      active = false
    }
  }, [token, status, query, offset])

  function changeFilter(value) {
    if (value === status && offset === 0) return

    setResponse(null)
    setError(null)
    setOffset(0)
    setStatus(value)
  }

  function handleSearch(event) {
    event.preventDefault()

    if (search.trim() === query && offset === 0) return

    setResponse(null)
    setError(null)
    setOffset(0)
    setQuery(search.trim())
  }

  function changePage(value) {
    setResponse(null)
    setError(null)
    setOffset(value)
  }

  if (!token) {
    return (
      <div className="profile-guest">
        <Luggage size={50} />
        <h1>Мои путешествия</h1>
        <p>Войди в аккаунт, чтобы увидеть свои поездки.</p>

        <Link to="/login" className="primary-button">
          Войти
        </Link>
      </div>
    )
  }

  return (
    <div className="trips-page">
      {showForm && (
        <TripForm onClose={() => setShowForm(false)} />
      )}

      <div className="page-header">
        <div>
          <h1>Мои путешествия</h1>
          <p>Коллекция твоих незабываемых приключений</p>
        </div>

        <button
          className="new-trip-button"
          onClick={() => setShowForm(true)}
        >
          + Новая поездка
        </button>
      </div>

      <div className="trips-toolbar">

        <form
          className="trips-search"
          onSubmit={handleSearch}
        >
          <Search size={20} />

          <input
            type="search"
            placeholder="Найти путешествие..."
            value={search}
            maxLength={120}
            onChange={e => setSearch(e.target.value)}
          />

          <button type="submit">Найти</button>
        </form>

        <div className="trips-filters">

          {filters.map(filter => (
            <button
              key={filter.value}
              className={
                status === filter.value
                  ? 'trip-filter active'
                  : 'trip-filter'
              }
              onClick={() => changeFilter(filter.value)}
            >
              {filter.label}
            </button>
          ))}

        </div>
      </div>

      {error ? (
        <div className="trips-empty">
          <h2>Не удалось загрузить путешествия</h2>

          <p>
            {error.status === 401
              ? 'Сессия истекла. Войди в аккаунт снова.'
              : 'Проверь подключение к серверу.'}
          </p>

          {error.status === 401 && (
            <Link to="/login" className="primary-button">
              Войти
            </Link>
          )}
        </div>
      ) : !response ? (
        <div className="trips-empty">
          <p>Загружаем путешествия...</p>
        </div>
      ) : response.items.length === 0 ? (
        <div className="trips-empty">

          <div className="trips-empty-icon">
            <Luggage size={45} />
          </div>

          <h2>
            {status || query
              ? 'Путешествия не найдены'
              : 'Твоя история только начинается'}
          </h2>

          <p>
            {status || query
              ? 'Попробуй изменить параметры поиска.'
              : 'Здесь будут храниться все твои путешествия.'}
          </p>

          <Link
            to="/wheel"
            className="primary-button"
          >
            <Compass size={19} />
            Вдохновиться путешествием
          </Link>

        </div>
      ) : (
        <>
          <p className="trips-count">
            Найдено путешествий: {response.total}
          </p>

          <div className="trips-grid">

            {response.items.map(trip => (
              <article
                className="trip-card"
                key={trip.id}
              >

                <div className="trip-cover">
                  <Compass size={60} />
                </div>

                <div className="trip-content">

                  <span
                    className={`trip-status ${trip.status}`}
                  >
                    {trip.status === 'wishlist' && (
                      <Heart size={15} />
                    )}

                    {trip.status === 'planned' && (
                      <CalendarDays size={15} />
                    )}

                    {trip.status === 'visited' && (
                      <CircleCheck size={15} />
                    )}

                    {statuses[trip.status]}
                  </span>

                  <h2>{trip.title}</h2>

                  <p>
                    {trip.description || 'Описание пока не добавлено'}
                  </p>

                  <div className="trip-info">
                    <CalendarDays size={18} />

                    {formatDate(trip.start_date)}
                    {' — '}
                    {formatDate(trip.end_date)}
                  </div>

                  <div className="trip-info">
                    <Wallet size={18} />

                    {trip.budget != null
                      ? `${trip.budget} ${trip.currency}`
                      : 'Бюджет не указан'}
                  </div>

                </div>
              </article>
            ))}

          </div>

          <div className="trips-pagination">

            <button
              disabled={offset === 0}
              onClick={() => changePage(offset - limit)}
            >
              Назад
            </button>

            <span>
              Страница {Math.floor(offset / limit) + 1}
            </span>

            <button
              disabled={offset + limit >= response.total}
              onClick={() => changePage(offset + limit)}
            >
              Далее
            </button>

          </div>
        </>
      )}

    </div>
  )
}

export default Trips
