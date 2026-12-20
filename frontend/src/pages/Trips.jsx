
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import {
  Luggage,
  Heart,
  CalendarDays,
  CircleCheck,
  Search,
  Wallet,
  Compass,
  MapPin,
  Pencil,
  Trash2,
  Plus
} from 'lucide-react'

import {
  getTrips,
  getTripForEdit,
  deleteTrip
} from '../api/trips'

import { getCountries, getCities } from '../api/catalog'
import { API_URL } from '../api/client'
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

function formatBudget(budget, currency) {
  if (budget == null) return 'Бюджет не указан'

  try {
    return new Intl.NumberFormat('ru-RU', {
      style: 'currency',
      currency
    }).format(Number(budget))
  } catch {
    return `${budget} ${currency}`
  }
}

function Trips({ token }) {
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const [reload, setReload] = useState(0)
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [response, setResponse] = useState(null)
  const [error, setError] = useState(null)

  // Совместные путешествия
  const [sharedTrips, setSharedTrips] = useState([])
  const [sharedLoading, setSharedLoading] = useState(true)
  const [sharedError, setSharedError] = useState('')

  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])
  const [catalogError, setCatalogError] = useState('')

  const limit = 20

  // Загружаем справочники

  useEffect(() => {
    if (!token) return

    let active = true

    Promise.all([
      getCountries(),
      getCities()
    ])
      .then(([countryData, cityData]) => {
        if (!active) return

        setCountries(countryData)
        setCities(cityData)
        setCatalogError('')
      })
      .catch(() => {
        if (active) {
          setCatalogError(
            'Не удалось загрузить фотографии и названия мест'
          )
        }
      })

    return () => {
      active = false
    }
  }, [token])

  // Загружаем собственные путешествия

  useEffect(() => {
    if (!token) return

    let active = true

    getTrips(token, {
      scope: 'owned',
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
  }, [token, status, query, offset, reload])

  // Загружаем совместные путешествия

  useEffect(() => {
    if (!token) return

    let active = true

    getTrips(token, {
      scope: 'shared',
      limit: 20,
      offset: 0
    })
      .then(data => {
        if (active) {
          setSharedTrips(data.items || [])
          setSharedError('')
        }
      })
      .catch(err => {
        if (active) {
          setSharedError(
            err.message ||
            'Не удалось загрузить совместные путешествия'
          )
        }
      })
      .finally(() => {
        if (active) {
          setSharedLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, reload])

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

  function refreshTrips() {
    setResponse(null)
    setError(null)
    setReload(prev => prev + 1)
  }

  function openCreateForm() {
    setEditing(null)
    setActionError('')
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditing(null)
  }

  function handleSaved() {
    closeForm()
    setStatus('')
    setSearch('')
    setQuery('')
    setOffset(0)
    refreshTrips()
  }

  // Редактирование путешествия

  async function handleEdit(trip) {
    if (busy) return

    setBusy(true)
    setActionError('')

    try {
      const result = await getTripForEdit(token, trip.id)

      setEditing(result)
      setShowForm(true)
    } catch (err) {
      setActionError(
        err.status === 401
          ? 'Сессия истекла. Войди в аккаунт снова.'
          : 'Не удалось открыть путешествие для редактирования.'
      )
    } finally {
      setBusy(false)
    }
  }

  // Удаление путешествия

  async function handleDelete(trip) {
    if (busy) return

    const confirmed = window.confirm(
      `Удалить путешествие «${trip.title}»? Его личные фотографии также будут удалены.`
    )

    if (!confirmed) return

    setBusy(true)
    setActionError('')

    try {
      await deleteTrip(token, trip.id)

      if (response?.items.length === 1 && offset > 0) {
        setOffset(Math.max(0, offset - limit))
      }

      refreshTrips()
    } catch (err) {
      setActionError(
        err.status === 401
          ? 'Сессия истекла. Войди в аккаунт снова.'
          : 'Не удалось удалить путешествие.'
      )
    } finally {
      setBusy(false)
    }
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
        <TripForm
          token={token}
          initialTrip={editing?.data}
          etag={editing?.etag}
          onClose={closeForm}
          onSaved={handleSaved}
        />
      )}

      <div className="page-header">
        <div>
          <h1>Мои путешествия</h1>
          <p>Коллекция твоих незабываемых приключений</p>
        </div>

        <button
          className="new-trip-button"
          onClick={openCreateForm}
          disabled={busy}
        >
          <Plus size={19} />
          Новая поездка
        </button>
      </div>

      {actionError && (
        <div className="auth-error" role="alert">
          {actionError}
        </div>
      )}

      {catalogError && (
        <p className="trips-count">{catalogError}</p>
      )}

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

      {/* Совместные путешествия */}

      <section className="shared-trips-section">

        <div className="shared-trips-header">
          <div>
            <h2>Совместные путешествия</h2>
            <p>Поездки, в которые тебя пригласили</p>
          </div>

          <span className="shared-trips-count">
            {sharedTrips.length}
          </span>
        </div>

        {sharedLoading ? (
          <p className="shared-trips-message">
            Загружаем совместные путешествия...
          </p>
        ) : sharedError ? (
          <div className="shared-trips-message">
            <p>{sharedError}</p>

            <button
              type="button"
              onClick={() => {
                setSharedLoading(true)
                setReload(prev => prev + 1)
              }}
            >
              Повторить
            </button>
          </div>
        ) : sharedTrips.length === 0 ? (
          <p className="shared-trips-message">
            Пока тебя не пригласили в другие путешествия.
          </p>
        ) : (
          <div className="shared-trips-grid">

            {sharedTrips.map(trip => (
              <article
                className="shared-trip-card"
                key={trip.id}
              >

                <div className="shared-trip-card-top">

                  <span
                    className={`shared-trip-role ${trip.access_role}`}
                  >
                    {trip.access_role === 'editor'
                      ? 'Редактор'
                      : 'Наблюдатель'}
                  </span>

                  <span className={`trip-status ${trip.status}`}>
                    {statuses[trip.status]}
                  </span>

                </div>

                <h3>{trip.title}</h3>

                <p className="shared-trip-dates">
                  <CalendarDays size={16} />

                  {formatDate(trip.start_date)}
                  {' — '}
                  {formatDate(trip.end_date)}
                </p>

                <Link
                  to={`/trips/${trip.id}`}
                  className="trip-open-button"
                >
                  Открыть путешествие →
                </Link>

              </article>
            ))}

          </div>
        )}

      </section>

      {/* Собственные путешествия */}

      {error ? (
        <div className="trips-empty">

          <h2>Не удалось загрузить путешествия</h2>

          <p>
            {error.status === 401
              ? 'Сессия истекла. Войди в аккаунт снова.'
              : 'Проверь подключение к серверу.'}
          </p>

          {error.status === 401 ? (
            <Link to="/login" className="primary-button">
              Войти
            </Link>
          ) : (
            <button
              className="new-trip-button"
              onClick={refreshTrips}
            >
              Повторить
            </button>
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

          <Link to="/wheel" className="primary-button">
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

            {response.items.map(trip => {

              const tripCities = trip.city_ids
                .map(id => cities.find(city => city.id === id))
                .filter(Boolean)

              const firstCity = tripCities[0]

              const country = countries.find(
                item => item.id === firstCity?.country_id
              )

              const photo = firstCity?.photo || country?.photo

              const locationNames = tripCities.map(city => {
                const cityCountry = countries.find(
                  item => item.id === city.country_id
                )

                return [city.name, cityCountry?.name]
                  .filter(Boolean)
                  .join(', ')
              })

              const canEdit =
                trip.access_role === 'owner' ||
                trip.access_role === 'editor'

              const canDelete =
                trip.access_role === 'owner'

              return (
                <article className="trip-card" key={trip.id}>

                  <div className="trip-cover">

                    <Compass size={60} />

                    {photo?.content_url && (
                      <img
                        key={photo.content_url}
                        src={`${API_URL}${photo.content_url}`}
                        alt={firstCity?.photo
                          ? firstCity.name
                          : country?.name || 'Путешествие'}
                        loading="lazy"
                        onError={e => {
                          e.currentTarget.style.display = 'none'
                        }}
                      />
                    )}

                  </div>

                  {photo && (
                    <div className="trip-photo-credit">

                      Фото: {photo.author}

                      {photo.credit && (
                        <> · {photo.credit}</>
                      )}

                      {' · '}

                      <a
                        href={photo.license_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {photo.license_code}
                      </a>

                      {' · '}

                      <a
                        href={photo.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Источник
                      </a>

                    </div>
                  )}

                  <div className="trip-content">

                    <span className={`trip-status ${trip.status}`}>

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

                    {locationNames.length > 0 && (
                      <div className="trip-info trip-location">
                        <MapPin size={18} />
                        <span>{locationNames.join(' · ')}</span>
                      </div>
                    )}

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

                      {formatBudget(trip.budget, trip.currency)}
                    </div>

                    <div className="trip-card-actions">

                      {canEdit && (
                        <button
                          className="trip-edit-button"
                          onClick={() => handleEdit(trip)}
                          disabled={busy}
                        >
                          <Pencil size={17} />
                          Редактировать
                        </button>
                      )}

                      {canDelete && (
                        <button
                          className="trip-delete-button"
                          onClick={() => handleDelete(trip)}
                          disabled={busy}
                          title="Удалить путешествие"
                          aria-label="Удалить путешествие"
                        >
                          <Trash2 size={19} />
                        </button>
                      )}

                    </div>

                    <Link
                      to={`/trips/${trip.id}`}
                      className="trip-open-button"
                    >
                      Подробнее →
                    </Link>

                  </div>
                </article>
              )
            })}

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
