
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import {
  Globe,
  MapPin,
  Luggage,
  CheckCircle,
  CalendarDays,
  Heart,
  BarChart3,
  ArrowRight,
  RefreshCw
} from 'lucide-react'

import { getTrips } from '../api/trips'
import { request } from '../api/client'
import { getVisitStats } from '../api/statistics'

import './Statistics.css'

const statuses = {
  wishlist: 'Хочу посетить',
  planned: 'Запланировано',
  visited: 'Посещено'
}

async function loadAllTrips(token) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const page = await getTrips(token, {
      scope: 'owned',
      limit,
      offset
    })

    items.push(...page.items)
    offset += page.items.length

    if (
      page.items.length === 0 ||
      offset >= page.total
    ) {
      break
    }
  }

  return items
}

function formatDate(value) {
  if (!value) return 'Дата не указана'

  return new Date(`${value.slice(0, 10)}T00:00:00`)
    .toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'long',
      year: 'numeric'
    })
}

function Statistics({ token }) {
  const [trips, setTrips] = useState([])
  const [mapData, setMapData] = useState(null)
  const [visitStats, setVisitStats] = useState(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [mapError, setMapError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let active = true

    setTrips([])
    setMapData(null)
    setVisitStats(null)
    setError('')
    setMapError('')

    if (!token) {
      setLoading(false)
      return
    }

    setLoading(true)

    async function loadStatistics() {
      try {
        const [
          tripsResult,
          mapResult,
          statsResult
        ] = await Promise.allSettled([
          loadAllTrips(token),

          request('/users/me/map', {
            token
          }),

          getVisitStats(token)
        ])

        if (!active) return

        if (tripsResult.status === 'fulfilled') {
          setTrips(tripsResult.value)
        } else {
          setError(
            tripsResult.reason?.message ||
            'Не удалось загрузить путешествия'
          )
        }

        if (mapResult.status === 'fulfilled') {
          setMapData(mapResult.value)
        } else {
          setMapError(
            'Не удалось загрузить данные карты.'
          )
        }

        if (statsResult.status === 'fulfilled') {
          setVisitStats(statsResult.value)
        }

      } catch (err) {
        if (active) {
          setError(
            err.message ||
            'Не удалось загрузить статистику'
          )
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadStatistics()

    return () => {
      active = false
    }
  }, [token, reload])

  // Статистика путешествий

  const totalTrips = trips.length

  const visitedTrips = trips.filter(
    trip => trip.status === 'visited'
  ).length

  const plannedTrips = trips.filter(
    trip => trip.status === 'planned'
  ).length

  const wishlistTrips = trips.filter(
    trip => trip.status === 'wishlist'
  ).length

  // Статистика стран и городов

  const countries = mapData?.countries || []
  const cities = mapData?.visited_cities || []

  const visitedCountries = countries.filter(
    country => country.statuses?.includes('visited')
  )

  const plannedCountries = countries.filter(
    country => country.statuses?.includes('planned')
  )

  const wishlistCountries = countries.filter(
    country => country.statuses?.includes('wishlist')
  )

  // Приоритет у нового API.
  // Если оно недоступно, используем данные карты.

  const countryCount =
    visitStats?.country_count ??
    (mapData ? visitedCountries.length : null)

  const cityCount =
    visitStats?.city_count ??
    (mapData ? cities.length : null)

  const completionRate = totalTrips > 0
    ? Math.round(visitedTrips / totalTrips * 100)
    : 0

  const recentTrips = [...trips]
    .sort((a, b) =>
      new Date(b.created_at) -
      new Date(a.created_at)
    )
    .slice(0, 5)

  const cards = [
    {
      label: 'Всего путешествий',
      value: totalTrips,
      icon: Luggage,
      color: '#66855d'
    },
    {
      label: 'Посещённые страны',
      value: countryCount,
      icon: Globe,
      color: '#66855d'
    },
    {
      label: 'Посещённые города',
      value: cityCount,
      icon: MapPin,
      color: '#638eae'
    },
    {
      label: 'Завершённые путешествия',
      value: visitedTrips,
      icon: CheckCircle,
      color: '#66855d'
    },
    {
      label: 'Запланированные поездки',
      value: plannedTrips,
      icon: CalendarDays,
      color: '#c4a160'
    },
    {
      label: 'В списке желаний',
      value: wishlistTrips,
      icon: Heart,
      color: '#c76d6d'
    }
  ]

  const distribution = [
    {
      label: 'Посещено',
      value: visitedTrips,
      color: '#8ca681'
    },
    {
      label: 'Запланировано',
      value: plannedTrips,
      color: '#dfb66f'
    },
    {
      label: 'Хочу посетить',
      value: wishlistTrips,
      color: '#8eafc9'
    }
  ]

  function refresh() {
    setReload(prev => prev + 1)
  }

  return (
    <div className="statistics-page">

      <div className="page-header">
        <div>
          <h1>Статистика путешествий</h1>
          <p>
            Следи за своими достижениями
            и открывай новые места
          </p>
        </div>
      </div>

      <div className="statistics-banner">

        <div>
          <span>Твоя история путешествий</span>

          <h2>Мир становится ближе</h2>

          <p>
            Каждое путешествие — новая глава
            твоей истории.
          </p>
        </div>

        <Globe size={85} strokeWidth={1} />

      </div>

      {!token ? (
        <div className="statistics-empty">

          <BarChart3 size={48} />

          <h2>Твоя статистика путешествий</h2>

          <p>
            Войди в аккаунт, чтобы увидеть
            свои достижения.
          </p>

          <Link
            to="/login"
            className="statistics-primary"
          >
            Войти в аккаунт
          </Link>

        </div>
      ) : loading ? (
        <div className="statistics-empty">

          <BarChart3 size={45} />

          <p>Загружаем статистику...</p>

        </div>
      ) : error ? (
        <div className="statistics-empty">

          <BarChart3 size={45} />

          <h2>Статистика недоступна</h2>

          <p>{error}</p>

          <button
            className="statistics-primary"
            onClick={refresh}
          >
            <RefreshCw size={17} />
            Повторить
          </button>

        </div>
      ) : (
        <>

          {/* Основные показатели */}

          <div className="statistics-grid">

            {cards.map(card => {
              const Icon = card.icon

              return (
                <article
                  className="statistics-card"
                  key={card.label}
                >

                  <div
                    className="statistics-card-icon"
                    style={{ color: card.color }}
                  >
                    <Icon size={28} />
                  </div>

                  <span>{card.label}</span>

                  <strong>
                    {card.value ?? '—'}
                  </strong>

                </article>
              )
            })}

          </div>

          {/* Распределение путешествий */}

          <section className="statistics-section">

            <div className="statistics-section-heading">

              <h2>Статусы путешествий</h2>

              <span>
                Всего: {totalTrips}
              </span>

            </div>

            {distribution.map(item => {

              const percentage = totalTrips > 0
                ? Math.round(
                    item.value / totalTrips * 100
                  )
                : 0

              return (
                <div
                  className="statistics-progress-item"
                  key={item.label}
                >

                  <div className="statistics-progress-label">

                    <span>{item.label}</span>

                    <strong>
                      {item.value} · {percentage}%
                    </strong>

                  </div>

                  <div className="statistics-progress-track">

                    <div
                      className="statistics-progress-fill"
                      style={{
                        width: `${percentage}%`,
                        background: item.color
                      }}
                    />

                  </div>

                </div>
              )
            })}

          </section>

          {/* Прогресс путешествий */}

          <section className="statistics-section">

            <h2>Твой прогресс</h2>

            <div className="statistics-completion">

              <div>

                <strong>
                  {completionRate}%
                </strong>

                <p>
                  Завершённых путешествий
                </p>

              </div>

              <CheckCircle
                size={55}
                color="#66855d"
                strokeWidth={1.3}
              />

            </div>

            <div className="statistics-progress-track">

              <div
                className="statistics-progress-fill"
                style={{
                  width: `${completionRate}%`,
                  background: '#8ca681'
                }}
              />

            </div>

            <p className="statistics-note">

              Посещено {visitedTrips} из {totalTrips}
              {' '}путешествий.

            </p>

          </section>

          {/* География путешествий */}

          <section className="statistics-section">

            <div className="statistics-section-heading">

              <h2>География путешествий</h2>

              <Link
                to="/profile"
                className="statistics-link"
              >
                Карта мира
                <ArrowRight size={17} />
              </Link>

            </div>

            {mapError ? (
              <>
                <p className="statistics-note">
                  {mapError}
                </p>

                <button
                  className="statistics-primary"
                  onClick={refresh}
                >
                  Повторить
                </button>
              </>
            ) : (
              <>

                <div className="statistics-geography">

                  <div>

                    <span>Посещённые страны</span>

                    <strong>
                      {countryCount ?? '—'}
                    </strong>

                  </div>

                  <div>

                    <span>Запланированные страны</span>

                    <strong>
                      {plannedCountries.length}
                    </strong>

                  </div>

                  <div>

                    <span>Страны в списке желаний</span>

                    <strong>
                      {wishlistCountries.length}
                    </strong>

                  </div>

                </div>

                {visitedCountries.length > 0 && (
                  <div className="statistics-country-list">

                    {visitedCountries.map(country => (
                      <span
                        className="statistics-country"
                        key={country.id}
                      >
                        <Globe size={15} />
                        {country.name}
                      </span>
                    ))}

                  </div>
                )}

                {cities.length > 0 && (
                  <>

                    <h3>Посещённые города</h3>

                    <div className="statistics-country-list">

                      {cities.map(city => (
                        <span
                          className="statistics-country"
                          key={city.id}
                        >
                          <MapPin size={15} />
                          {city.name}
                        </span>
                      ))}

                    </div>

                  </>
                )}

                {visitedCountries.length === 0 &&
                  cities.length === 0 && (
                    <p className="statistics-note">
                      Отметь путешествие как посещённое,
                      чтобы увидеть здесь новые страны
                      и города.
                    </p>
                  )}

              </>
            )}

          </section>

          {/* Последние путешествия */}

          <section className="statistics-section">

            <div className="statistics-section-heading">

              <h2>Последние путешествия</h2>

              <Link
                to="/trips"
                className="statistics-link"
              >
                Все путешествия
                <ArrowRight size={17} />
              </Link>

            </div>

            {recentTrips.length === 0 ? (
              <div className="statistics-empty">

                <Luggage size={38} />

                <p>
                  У тебя пока нет путешествий.
                </p>

                <Link
                  to="/trips"
                  className="statistics-primary"
                >
                  Создать путешествие
                </Link>

              </div>
            ) : (
              <div className="statistics-recent-list">

                {recentTrips.map(trip => (
                  <Link
                    to={`/trips/${trip.id}`}
                    className="statistics-trip"
                    key={trip.id}
                  >

                    <div className="statistics-trip-icon">
                      <Luggage size={23} />
                    </div>

                    <div className="statistics-trip-info">

                      <strong>{trip.title}</strong>

                      <span>
                        {formatDate(trip.start_date)}
                      </span>

                    </div>

                    <span
                      className={
                        `statistics-status ${trip.status}`
                      }
                    >
                      {statuses[trip.status] || trip.status}
                    </span>

                    <ArrowRight
                      size={18}
                      color="#66855d"
                    />

                  </Link>
                ))}

              </div>
            )}

          </section>

        </>
      )}

    </div>
  )
}

export default Statistics
