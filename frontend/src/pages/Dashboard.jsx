
import { useState, useEffect } from 'react'
import TravelCalendar from '../components/TravelCalendar'

import {
  Plus,
  MapPin,
  Globe,
  CalendarDays,
  Compass,
  Luggage,
  Plane
} from 'lucide-react'

import { Link } from 'react-router-dom'
import { getTrips } from '../api/trips'
import { getCountries, getCities } from '../api/catalog'
import { request, API_URL } from '../api/client'

import './Dashboard.css'

const statuses = {
  wishlist: 'Хочу посетить',
  planned: 'Запланировано',
  visited: 'Посещено'
}

function dateKey(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

function formatDate(date) {
  if (!date) return 'Дата не указана'

  return new Date(date + 'T00:00:00')
    .toLocaleDateString('ru-RU')
}

async function getAllTrips(token) {
  const items = []
  let offset = 0
  const limit = 100

  while (true) {
    const page = await getTrips(token, {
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

function Dashboard({ token, profile }) {
  const [trips, setTrips] = useState([])
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])
  const [mapData, setMapData] = useState(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!token) return

    let active = true

    async function loadDashboard() {
      const results = await Promise.allSettled([
        getAllTrips(token),
        getCountries(),
        getCities(),
        request('/users/me/map', { token })
      ])

      if (!active) return

      const [
        tripsResult,
        countriesResult,
        citiesResult,
        mapResult
      ] = results

      if (tripsResult.status === 'fulfilled') {
        setTrips(tripsResult.value)
      }

      if (countriesResult.status === 'fulfilled') {
        setCountries(countriesResult.value)
      }

      if (citiesResult.status === 'fulfilled') {
        setCities(citiesResult.value)
      }

      if (mapResult.status === 'fulfilled') {
        setMapData(mapResult.value)
      } else {
        setMapData(null)
      }

      setError(
        results.some(result => result.status === 'rejected')
          ? 'Не удалось загрузить часть данных. Попробуй ещё раз.'
          : ''
      )

      setLoading(false)
    }

    loadDashboard()

    return () => {
      active = false
    }
  }, [token, reload])

  const visitedCountries = mapData
    ? mapData.countries.filter(country =>
        country.statuses.includes('visited')
      ).length
    : null

  const visitedCities = mapData
    ? mapData.visited_cities.length
    : null

  const plannedTrips = trips.filter(
    trip => trip.status === 'planned'
  )

  const today = dateKey(new Date())

  const nextTrip = plannedTrips
    .filter(trip =>
      trip.start_date && trip.start_date >= today
    )
    .sort((a, b) =>
      a.start_date.localeCompare(b.start_date)
    )[0]

  const daysLeft = nextTrip
    ? Math.round(
        (Date.parse(nextTrip.start_date) -
          Date.parse(today)) / 86400000
      )
    : null

  const recentTrips = [...trips]
    .sort((a, b) =>
      b.created_at.localeCompare(a.created_at)
    )
    .slice(0, 3)

  function getTripLocation(trip) {
    const tripCities = trip.city_ids
      .map(id => cities.find(city => city.id === id))
      .filter(Boolean)

    const city = tripCities[0]

    const country = countries.find(
      item => item.id === city?.country_id
    )

    return {
      city,
      country,
      photo: city?.photo || country?.photo
    }
  }

  return (
    <div className="dashboard">

      <div className="page-header">
        <div>
          <h1>
            Привет, {profile?.display_name || 'путешественник'}!
          </h1>

          <p>Куда отправимся в следующий раз?</p>
        </div>

        <Link
          to={token ? '/trips' : '/login'}
          className="primary-button"
        >
          <Plus size={19} />
          Новая поездка
        </Link>
      </div>

      {!token ? (
        <div className="dashboard-empty">
          <Compass size={48} />

          <h2>Твои приключения начинаются здесь</h2>

          <p>
            Войди в аккаунт, чтобы планировать путешествия
            и сохранять любимые места.
          </p>

          <Link to="/login" className="primary-button">
            Войти
          </Link>
        </div>
      ) : loading ? (
        <div className="dashboard-empty">
          <p>Загружаем твои путешествия...</p>
        </div>
      ) : (
        <>
          {error && (
            <div className="dashboard-error">
              <span>{error}</span>

              <button
                onClick={() => setReload(prev => prev + 1)}
              >
                Повторить
              </button>
            </div>
          )}

          <div className="dashboard-stats">

            <div className="dashboard-stat">
              <div className="dashboard-stat-icon">
                <Globe size={25} />
              </div>

              <div>
                <span>Посещено стран</span>
                <h2>{visitedCountries ?? '—'}</h2>
              </div>
            </div>

            <div className="dashboard-stat">
              <div className="dashboard-stat-icon">
                <MapPin size={25} />
              </div>

              <div>
                <span>Посещено городов</span>
                <h2>{visitedCities ?? '—'}</h2>
              </div>
            </div>

            <div className="dashboard-stat">
              <div className="dashboard-stat-icon">
                <CalendarDays size={25} />
              </div>

              <div>
                <span>Запланировано поездок</span>
                <h2>{plannedTrips.length}</h2>
              </div>
            </div>

          </div>

          <section className="dashboard-next-trip">

            <div className="dashboard-next-info">
              <Plane size={30} />

              <div>
                <span>Следующее путешествие</span>

                <h2>
                  {nextTrip
                    ? nextTrip.title
                    : 'Время планировать приключения!'}
                </h2>

                <p>
                  {nextTrip
                    ? formatDate(nextTrip.start_date)
                    : 'Ближайшая поездка пока не запланирована'}
                </p>
              </div>
            </div>

            {nextTrip ? (
              <div className="dashboard-countdown">
                <strong>{daysLeft}</strong>
                <span>Дней до поездки</span>
              </div>
            ) : (
              <Link to="/trips" className="primary-button">
                Запланировать
              </Link>
            )}

          </section>

          <div className="dashboard-top">

            <section className="destinations">

              <div className="dashboard-section-header">
                <h2>Мои путешествия</h2>

                <Link to="/trips">
                  Все путешествия →
                </Link>
              </div>

              {recentTrips.length === 0 ? (
                <div className="dashboard-empty">

                  <Luggage size={45} />

                  <h3>Здесь пока нет путешествий</h3>

                  <p>Создай свою первую поездку!</p>

                  <Link to="/trips" className="primary-button">
                    Добавить поездку
                  </Link>

                </div>
              ) : (
                <div className="trip-grid">

                  {recentTrips.map(trip => {
                    const { city, country, photo } =
                      getTripLocation(trip)

                    return (
                      <article
                        className="dashboard-trip"
                        key={trip.id}
                      >

                        <Link
                          to="/trips"
                          className="dashboard-trip-cover"
                        >
                          <Compass size={50} />

                          {photo?.content_url && (
                            <img
                              key={photo.content_url}
                              src={`${API_URL}${photo.content_url}`}
                              alt={
                                city?.photo
                                  ? city.name
                                  : country?.name || trip.title
                              }
                              loading="lazy"
                              onError={e => {
                                e.currentTarget.style.display = 'none'
                              }}
                            />
                          )}

                          <div className="dashboard-trip-overlay">

                            <span className="dashboard-trip-status">
                              {statuses[trip.status]}
                            </span>

                            <h3>{trip.title}</h3>

                            <p>
                              <MapPin size={15} />

                              {[city?.name, country?.name]
                                .filter(Boolean)
                                .join(', ') || 'Место путешествия'}
                            </p>

                          </div>
                        </Link>

                        {photo && (
                          <div className="dashboard-photo-credit">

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

                      </article>
                    )
                  })}

                </div>
              )}

            </section>

            {}

            <TravelCalendar
              trips={trips}
              variant="home"
            />

          </div>
        </>
      )}

    </div>
  )
}

export default Dashboard
