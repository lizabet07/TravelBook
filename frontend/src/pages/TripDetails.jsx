import { useState, useEffect } from 'react'
import { Link, useParams, useNavigate } from 'react-router-dom'

import {
  ArrowLeft,
  MapPin,
  CalendarDays,
  Wallet,
  Compass,
  Pencil,
  Trash2,
  Globe,
  Luggage,
  Users,
  Download
} from 'lucide-react'

import {
  getTripForEdit,
  deleteTrip,
  exportTripPdf
} from '../api/trips'

import {
  getCountries,
  getCities
} from '../api/catalog'

import {
  getTripPhotos,
  getTripPhotoContent
} from '../api/photos'

import { API_URL } from '../api/client'

import TripForm from '../components/TripForm'
import TripMap from '../components/TripMap'
import TripMembers from '../components/TripMembers'
import TripExpenses from '../components/TripExpenses'
import './TripDetails.css'
import './TripDetailsPrint.css'
import TripOrganizer from '../components/TripOrganizer'
import TripCountdown from '../components/TripCountdown'
const statuses = {
  wishlist: 'Хочу посетить',
  planned: 'Запланировано',
  visited: 'Посещено'
}

const roles = {
  owner: 'Владелец',
  editor: 'Редактор',
  viewer: 'Наблюдатель'
}

function formatDate(date) {
  if (!date) return 'Не указана'

  return new Date(date + 'T00:00:00')
    .toLocaleDateString('ru-RU')
}

function formatBudget(budget, currency) {
  if (budget == null) return 'Не указан'

  try {
    return new Intl.NumberFormat('ru-RU', {
      style: 'currency',
      currency
    }).format(Number(budget))
  } catch {
    return `${budget} ${currency}`
  }
}

// Фотография из каталога
function CatalogPhoto({ photo, name }) {
  const [failed, setFailed] = useState(false)

  return (
    <>
      <div className="td-photo">
        <Compass size={65} />

        {photo?.content_url && !failed && (
          <img
            src={`${API_URL.replace(/\/$/, '')}/${photo.content_url.replace(/^\//, '')}`}
            alt={name}
            onError={() => setFailed(true)}
          />
        )}
      </div>

      {photo?.content_url && !failed && (
        <div className="td-photo-credit">
          Фото: {photo.author}

          {photo.credit && <> · {photo.credit}</>}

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
    </>
  )
}

function TripDetails({ token }) {
  const { id } = useParams()
  const navigate = useNavigate()

  const [trip, setTrip] = useState(null)
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [catalogError, setCatalogError] = useState('')
  const [actionError, setActionError] = useState('')
  const [reload, setReload] = useState(0)

  const [editing, setEditing] = useState(null)
  const [busy, setBusy] = useState(false)

  // Фотографии путешествия
  const [tripPhotos, setTripPhotos] = useState([])
  const [tripPhotoUrls, setTripPhotoUrls] = useState({})
  const [tripPhotoErrors, setTripPhotoErrors] = useState({})
  const [tripPhotosLoading, setTripPhotosLoading] = useState(false)
  const [tripPhotosError, setTripPhotosError] = useState('')
  const [loadedTripToken, setLoadedTripToken] = useState(null)

  const canViewPhotos =
    Boolean(token) &&
    loadedTripToken === token &&
    !loading &&
    !error &&
    String(trip?.id) === String(id) &&
    trip?.access_role === 'owner'

  // Загружаем путешествие
  useEffect(() => {
    if (!token) return

    let active = true

    setLoading(true)

    getTripForEdit(token, id)
      .then(result => {
        if (!active) return

        setTrip(result.data)
        setLoadedTripToken(token)
        setError(null)
      })
      .catch(err => {
        if (active) setError(err)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, id, reload])

  // Загружаем страны и города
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
            'Не удалось загрузить информацию о городах.'
          )
        }
      })

    return () => {
      active = false
    }
  }, [token, reload])

  // Загружаем список личных фотографий путешествия
  useEffect(() => {
    setTripPhotos([])
    setTripPhotosError('')

    if (!canViewPhotos) {
      setTripPhotosLoading(false)
      return
    }

    let active = true

    setTripPhotosLoading(true)

    getTripPhotos(token, id)
      .then(result => {
        if (!active) return

        setTripPhotos(result.items || [])
      })
      .catch(err => {
        if (active) {
          setTripPhotosError(
            err.message || 'Не удалось загрузить фотографии.'
          )
        }
      })
      .finally(() => {
        if (active) {
          setTripPhotosLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, id, reload, canViewPhotos])

  // Загружаем содержимое фотографий с авторизацией
  useEffect(() => {
    let active = true
    const objectUrls = []

    setTripPhotoUrls({})
    setTripPhotoErrors({})

    if (!canViewPhotos || tripPhotos.length === 0) {
      return () => {
        active = false
      }
    }

    async function loadPhoto(photo) {
      try {
        const blob = await getTripPhotoContent(
          token,
          id,
          photo.id
        )

        if (!active) return

        const objectUrl = URL.createObjectURL(blob)

        objectUrls.push(objectUrl)

        setTripPhotoUrls(prev => ({
          ...prev,
          [photo.id]: objectUrl
        }))

      } catch (err) {
        console.error(
          'Ошибка загрузки фотографии путешествия:',
          photo.id,
          err
        )

        if (active) {
          setTripPhotoErrors(prev => ({
            ...prev,
            [photo.id]:
              err.message || 'Не удалось загрузить фотографию'
          }))
        }
      }
    }

    tripPhotos.forEach(photo => {
      loadPhoto(photo)
    })

    // Освобождаем временные ссылки
    return () => {
      active = false

      objectUrls.forEach(url => {
        URL.revokeObjectURL(url)
      })
    }
  }, [tripPhotos, token, id, canViewPhotos])

  // Обновление страницы путешествия
  function refreshDetails() {
    setError(null)
    setLoading(true)
    setReload(prev => prev + 1)
  }

  // Редактирование
  async function handleEdit() {
    if (busy) return

    setBusy(true)
    setActionError('')

    try {
      const result = await getTripForEdit(token, id)

      setEditing(result)
    } catch {
      setActionError(
        'Не удалось открыть форму редактирования.'
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleDownloadPdf() {
    if (!token || !trip || busy) return

    setBusy(true)
    setActionError('')

    try {
      const blob = await exportTripPdf(token, id)

      if (
        !blob ||
        await blob.slice(0, 5).text() !== '%PDF-'
      ) {
        throw new Error('Сервер не вернул PDF-файл')
      }

      const url = URL.createObjectURL(blob)

      const link = document.createElement('a')

      link.href = url
      link.download = `travelbook-trip-${id}.pdf`

      document.body.appendChild(link)

      link.click()
      link.remove()

      setTimeout(() => {
        URL.revokeObjectURL(url)
      }, 30000)

    } catch (err) {
      setActionError(
        `Не удалось скачать PDF: ${err.message || 'Ошибка сервера'
        }. Можно воспользоваться печатью.`
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleDownloadPdf() {
    if (!token || !trip || busy) return

    setBusy(true)
    setActionError('')

    try {
      const blob = await exportTripPdf(token, id)

      if (
        !blob ||
        await blob.slice(0, 5).text() !== '%PDF-'
      ) {
        throw new Error('Сервер не вернул PDF-файл')
      }

      const url = URL.createObjectURL(blob)

      const link = document.createElement('a')

      link.href = url
      link.download = `travelbook-trip-${id}.pdf`

      document.body.appendChild(link)

      link.click()
      link.remove()

      setTimeout(() => {
        URL.revokeObjectURL(url)
      }, 30000)

    } catch (err) {
      setActionError(
        `Не удалось скачать PDF: ${err.message || 'Ошибка сервера'
        }. Можно воспользоваться печатью.`
      )
    } finally {
      setBusy(false)
    }
  }

  // Удаление
  async function handleDelete() {
    if (busy) return

    const confirmed = window.confirm(
      `Удалить путешествие «${trip.title}»? Его личные фотографии также будут удалены.`
    )

    if (!confirmed) return

    setBusy(true)
    setActionError('')

    try {
      await deleteTrip(token, id)

      navigate('/trips', { replace: true })
    } catch {
      setActionError('Не удалось удалить путешествие.')
    } finally {
      setBusy(false)
    }
  }

  // Если пользователь не авторизован
  if (!token) {
    return (
      <div className="profile-guest">
        <Luggage size={50} />

        <h1>Информация о путешествии</h1>

        <p>Войди в аккаунт, чтобы открыть путешествие.</p>

        <Link to="/login" className="primary-button">
          Войти
        </Link>
      </div>
    )
  }

  if (loading || (!error && String(trip?.id) !== String(id))) {
    return (
      <div className="td-empty">
        <Compass size={45} />
        <p>Загружаем путешествие...</p>
      </div>
    )
  }

  if (error || !trip) {
    return (
      <div className="td-empty">
        <h2>Не удалось открыть путешествие</h2>

        <p>
          {error?.status === 404
            ? 'Путешествие не найдено или у тебя нет доступа.'
            : error?.status === 401
              ? 'Необходимо войти в аккаунт заново.'
              : 'Проверь подключение к серверу.'}
        </p>

        {error?.status === 401 ? (
          <Link to="/login" className="td-button">
            Войти
          </Link>
        ) : (
          <button
            className="td-button"
            onClick={refreshDetails}
          >
            Повторить
          </button>
        )}

        <Link to="/trips" className="td-back">
          <ArrowLeft size={18} />
          Мои путешествия
        </Link>
      </div>
    )
  }

  const tripCityIds = trip.city_ids || []

  const tripCities = tripCityIds
    .map(cityId =>
      cities.find(
        city => String(city.id) === String(cityId)
      )
    )
    .filter(Boolean)

  const firstCity = tripCities[0]

  const firstCountry = countries.find(
    country =>
      String(country.id) === String(firstCity?.country_id)
  )

  const mainPhoto =
    firstCity?.photo || firstCountry?.photo

  const tripCountries = countries.filter(country =>
    tripCities.some(city =>
      String(city.country_id) === String(country.id)
    )
  )

  const canEdit =
    trip.access_role === 'owner' ||
    trip.access_role === 'editor'

  const canDelete = trip.access_role === 'owner'

  return (
    <div className="trip-details-page">

      {/* Форма редактирования */}
      {editing && (
        <TripForm
          token={token}
          initialTrip={editing.data}
          etag={editing.etag}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            refreshDetails()
          }}
        />
      )}

      {/* Версия страницы для сохранения в PDF */}
      <section className="td-pdf-document">

        <header className="td-pdf-header">
          <p className="td-pdf-brand">
            TravelBook · Путешествие
          </p>

          <h1>{trip.title}</h1>

          <span className="td-pdf-status">
            {statuses[trip.status] || trip.status}
          </span>
        </header>

        <div className="td-pdf-info-grid">

          <div className="td-pdf-info-card">
            <span>Даты путешествия</span>
            <strong>
              {formatDate(trip.start_date)}
              {' — '}
              {formatDate(trip.end_date)}
            </strong>
          </div>

          <div className="td-pdf-info-card">
            <span>Бюджет</span>
            <strong>
              {formatBudget(trip.budget, trip.currency)}
            </strong>
          </div>

          <div className="td-pdf-info-card">
            <span>Страны</span>
            <strong>
              {tripCountries.length
                ? tripCountries.map(country => country.name).join(', ')
                : 'Не указаны'}
            </strong>
          </div>

          <div className="td-pdf-info-card">
            <span>Количество городов</span>
            <strong>{tripCities.length}</strong>
          </div>

        </div>

        <section className="td-pdf-section">
          <h2>О путешествии</h2>

          <p>
            {trip.description || 'Описание пока не добавлено.'}
          </p>
        </section>

        {mainPhoto?.content_url && (
          <section className="td-pdf-section">
            <h2>Главная фотография</h2>

            <img
              className="td-pdf-main-photo"
              src={`${API_URL.replace(/\/$/, '')}/${mainPhoto.content_url.replace(/^\//, '')}`}
              alt={firstCity?.name || firstCountry?.name || trip.title}
            />

            {mainPhoto.author && (
              <small className="td-pdf-credit">
                Фото: {mainPhoto.author}
                {mainPhoto.credit ? ` · ${mainPhoto.credit}` : ''}
                {mainPhoto.license_code ? ` · ${mainPhoto.license_code}` : ''}
              </small>
            )}
          </section>
        )}

        <section className="td-pdf-section">
          <h2>Города путешествия</h2>

          {tripCities.length === 0 ? (
            <p>Города пока не добавлены.</p>
          ) : (
            <div className="td-pdf-city-list">

              {tripCities.map(city => {
                const country = countries.find(
                  item => String(item.id) === String(city.country_id)
                )

                const photo = city.photo || country?.photo

                return (
                  <article
                    className="td-pdf-city-card"
                    key={city.id}
                  >

                    {photo?.content_url && (
                      <img
                        src={`${API_URL.replace(/\/$/, '')}/${photo.content_url.replace(/^\//, '')}`}
                        alt={city.name}
                      />
                    )}

                    <div>
                      <h3>{city.name}</h3>

                      <p className="td-pdf-city-country">
                        {country?.name || 'Страна не указана'}
                      </p>

                      <p>
                        {city.description || 'Описание пока не добавлено.'}
                      </p>
                    </div>

                  </article>
                )
              })}

            </div>
          )}
        </section>

        {canViewPhotos && tripPhotos.length > 0 && (
          <section className="td-pdf-section">
            <h2>Фотографии путешествия</h2>

            <div className="td-pdf-photo-grid">

              {tripPhotos.map(photo => (
                tripPhotoUrls[photo.id] ? (
                  <figure
                    className="td-pdf-photo-card"
                    key={photo.id}
                  >
                    <img
                      src={tripPhotoUrls[photo.id]}
                      alt={photo.caption || 'Фотография путешествия'}
                    />

                    {photo.caption && (
                      <figcaption>{photo.caption}</figcaption>
                    )}
                  </figure>
                ) : null
              ))}

            </div>
          </section>
        )}

        <footer className="td-pdf-footer">
          Создано в TravelBook
        </footer>

      </section>

      <Link to="/trips" className="td-back">
        <ArrowLeft size={20} />
        Все путешествия
      </Link>

      {/* Заголовок */}
      <div className="td-header">

        <div>
          <span className={`td-status ${trip.status}`}>
            {statuses[trip.status]}
          </span>

          <h1>{trip.title}</h1>

          <p>
            <MapPin size={18} />

            {tripCities
              .map(city => city.name)
              .join(' · ') || 'Места путешествия'}
          </p>
        </div>

        <div className="td-actions">

          <button
            type="button"
            className="td-button td-pdf-button"
            onClick={handleDownloadPdf}
            disabled={busy}
          >
            <Download size={18} />
            Скачать PDF
          </button>

          <button
            type="button"
            className="td-button"
            onClick={() => window.print()}
            disabled={busy}
          >
            Печать
          </button>

          {canEdit && (
            <button
              className="td-button"
              disabled={busy}
              onClick={handleEdit}
            >
              <Pencil size={18} />
              Редактировать
            </button>
          )}

          {canDelete && (
            <button
              className="td-delete"
              disabled={busy}
              onClick={handleDelete}
            >
              <Trash2 size={18} />
              Удалить
            </button>
          )}

        </div>

      </div>

      {actionError && (
        <div className="auth-error" role="alert">
          {actionError}
        </div>
      )}

      {catalogError && (
        <p className="td-warning">{catalogError}</p>
      )}

      {/* Главная фотография из каталога */}
      <section className="td-hero">

        <CatalogPhoto
          key={mainPhoto?.content_url || id}
          photo={mainPhoto}
          name={
            firstCity?.photo
              ? firstCity.name
              : firstCountry?.name || trip.title
          }
        />

      </section>

      {/* Основная информация */}
      <div className="td-stats">

        <div className="td-stat">
          <div className="td-stat-icon">
            <CalendarDays size={24} />
          </div>

          <div>
            <span>Даты путешествия</span>

            <strong>
              {formatDate(trip.start_date)}
              {' — '}
              {formatDate(trip.end_date)}
            </strong>
          </div>
        </div>

        <div className="td-stat">
          <div className="td-stat-icon">
            <Wallet size={24} />
          </div>

          <div>
            <span>Бюджет путешествия</span>

            <strong>
              {formatBudget(trip.budget, trip.currency)}
            </strong>
          </div>
        </div>

        <div className="td-stat">
          <div className="td-stat-icon">
            <Globe size={24} />
          </div>

          <div>
            <span>Страны и города</span>

            <strong>
              {tripCities.length === tripCityIds.length &&
                tripCities.every(city =>
                  countries.some(country =>
                    String(country.id) === String(city.country_id)
                  )
                )
                ? tripCountries.length
                : '—'} стран · {tripCityIds.length} городов
            </strong>
          </div>
        </div>

        <div className="td-stat">
          <div className="td-stat-icon">
            <Users size={24} />
          </div>

          <div>
            <span>Твой доступ</span>
            <strong>
              {roles[trip.access_role] || 'Не указан'}
            </strong>
          </div>
        </div>

      </div>

      {/* Обратный отсчёт */}
      {canViewPhotos && (
        <TripCountdown
          key={id}
          token={token}
          tripId={id}
          status={trip.status}
          startDate={trip.start_date}
        />
      )}

      {/* Описание */}
      <section className="td-section">
        <h2>О путешествии</h2>

        <p className="td-description">
          {trip.description || 'Описание пока не добавлено.'}
        </p>
      </section>

      {/* Галерея фотографий */}
      {canViewPhotos && (
        <section className="td-section td-trip-gallery">

          <h2>Фотографии путешествия</h2>

          {tripPhotosLoading && (
            <p>Загружаем фотографии...</p>
          )}

          {tripPhotosError && (
            <p className="td-warning">
              {tripPhotosError}
            </p>
          )}

          {!tripPhotosLoading &&
            !tripPhotosError &&
            tripPhotos.length === 0 && (
              <p className="td-description">
                Фотографии пока не добавлены.
                Нажми «Редактировать», чтобы загрузить первые фотографии.
              </p>
            )}

          {tripPhotos.length > 0 && (
            <div className="td-trip-photos-grid">

              {tripPhotos.map(photo => (
                <article
                  className="td-trip-photo-card"
                  key={photo.id}
                >

                  <div className="td-trip-photo-image">

                    {tripPhotoUrls[photo.id] ? (
                      <img
                        src={tripPhotoUrls[photo.id]}
                        alt={
                          photo.caption ||
                          'Фотография путешествия'
                        }
                      />
                    ) : (
                      <div className="td-trip-photo-placeholder">
                        {tripPhotoErrors[photo.id] ||
                          'Загружаем фотографию...'}
                      </div>
                    )}

                  </div>

                  {photo.caption && (
                    <p className="td-trip-photo-caption">
                      {photo.caption}
                    </p>
                  )}

                </article>
              ))}

            </div>
          )}

        </section>
      )}

      {/* План путешествия и список вещей */}
      {canViewPhotos && (
        <TripOrganizer
          key={id}
          token={token}
          tripId={id}
          startDate={trip.start_date}
          cityIds={trip.city_ids || []}
        />
      )}

      {/* Фактические расходы */}
      {canViewPhotos && (
        <TripExpenses
          key={id}
          token={token}
          tripId={id}
        />
      )}

      {/* Участники путешествия */}
      <TripMembers
        key={`${id}-${trip.access_role}`}
        token={token}
        tripId={id}
        accessRole={trip.access_role}
      />

      {/* Карта */}
      <TripMap
        key={`${id}-${reload}`}
        token={token}
        tripId={id}
      />

      {/* Города путешествия */}
      <section className="td-section">

        <h2>Города путешествия</h2>

        <div className="td-cities">

          {tripCities.map(city => {
            const country = countries.find(
              item =>
                String(item.id) === String(city.country_id)
            )

            return (
              <article className="td-city" key={city.id}>

                <CatalogPhoto
                  key={
                    city.photo?.content_url ||
                    country?.photo?.content_url ||
                    city.id
                  }
                  photo={city.photo || country?.photo}
                  name={
                    city.photo
                      ? city.name
                      : country?.name || city.name
                  }
                />

                <div className="td-city-content">

                  <h3>{city.name}</h3>

                  <p>
                    <MapPin size={16} />
                    {country?.name || 'Страна не указана'}
                  </p>

                  <p className="td-city-description">
                    {city.description ||
                      'Описание пока не добавлено.'}
                  </p>

                </div>

              </article>
            )
          })}

        </div>

        {tripCities.length === 0 && (
          <p>Информация о городах пока недоступна.</p>
        )}

      </section>

    </div>
  )
}

export default TripDetails
