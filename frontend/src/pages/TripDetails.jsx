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
import TripOrganizer from '../components/TripOrganizer'
import TripCountdown from '../components/TripCountdown'

import './TripDetails.css'
import './TripDetailsPrint.css'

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

  return new Date(`${date}T00:00:00`)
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

function getPhotoUrl(photo) {
  if (!photo?.content_url) return null

  return `${API_URL.replace(/\/$/, '')}/${photo.content_url.replace(/^\//, '')}`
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
            src={getPhotoUrl(photo)}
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

  // Проверка прав доступа

  const canViewTripFeatures =
    Boolean(token) &&
    loadedTripToken === token &&
    !loading &&
    !error &&
    String(trip?.id) === String(id) &&
    ['owner', 'editor', 'viewer'].includes(trip?.access_role)

  const canEditTripFeatures =
    canViewTripFeatures &&
    ['owner', 'editor'].includes(trip?.access_role)

  const canViewPhotos =
    canViewTripFeatures &&
    trip?.access_role === 'owner'

  const canEdit = canEditTripFeatures

  const canDelete =
    canViewTripFeatures &&
    trip?.access_role === 'owner'

  // Загружаем путешествие

  useEffect(() => {
    if (!token) return

    let active = true

    setLoading(true)
    setError(null)
    setEditing(null)

    getTripForEdit(token, id)
      .then(result => {
        if (!active) return

        setTrip(result.data)
        setLoadedTripToken(token)
        setError(null)
      })
      .catch(err => {
        if (active) {
          setError(err)
          setTrip(null)
          setLoadedTripToken(null)
        }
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

  // Загружаем личные фотографии.
  // Доступ есть только у владельца.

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
            err.message ||
            'Не удалось загрузить фотографии.'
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
              err.message ||
              'Не удалось загрузить фотографию'
          }))
        }
      }
    }

    tripPhotos.forEach(photo => {
      loadPhoto(photo)
    })

    return () => {
      active = false

      objectUrls.forEach(url => {
        URL.revokeObjectURL(url)
      })
    }
  }, [tripPhotos, token, id, canViewPhotos])

  // Обновление путешествия

  function refreshDetails() {
    setError(null)
    setLoading(true)
    setReload(prev => prev + 1)
  }

  // Редактирование путешествия

  async function handleEdit() {
    if (!canEdit || busy) return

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

  // Скачивание PDF с сервера

  async function handleDownloadPdf() {
    if (!canViewTripFeatures || busy) return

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

  // Удаление путешествия

  async function handleDelete() {
    if (!canDelete || busy) return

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
      setActionError(
        'Не удалось удалить путешествие.'
      )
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

        <p>
          Войди в аккаунт, чтобы открыть путешествие.
        </p>

        <Link
          to="/login"
          className="primary-button"
        >
          Войти
        </Link>
      </div>
    )
  }

  // Состояние загрузки

  if (
    loading ||
    (!error && loadedTripToken !== token) ||
    (!error && String(trip?.id) !== String(id))
  ) {
    return (
      <div className="trip-details">
        <Link to="/trips" className="td-back">
          <ArrowLeft size={20} />
          Все путешествия
        </Link>

        <section className="td-section">
          <p>Загружаем путешествие...</p>
        </section>
      </div>
    )
  }

  // Ошибка загрузки

  if (error || !trip || !canViewTripFeatures) {
    return (
      <div className="trip-details">

        <Link to="/trips" className="td-back">
          <ArrowLeft size={20} />
          Все путешествия
        </Link>

        <section className="td-section">

          <h2>Путешествие недоступно</h2>

          <p className="td-warning">
            {error?.status === 404
              ? 'Путешествие не найдено.'
              : error?.status === 403
                ? 'У тебя нет доступа к путешествию.'
                : error?.message ||
                'Не удалось открыть путешествие.'}
          </p>

          <button
            type="button"
            className="td-button"
            onClick={refreshDetails}
          >
            Повторить
          </button>

        </section>

      </div>
    )
  }

  // Получаем города и страны путешествия

  const tripCityIds = trip.city_ids || []

  const tripCities = tripCityIds
    .map(cityId =>
      cities.find(
        city => String(city.id) === String(cityId)
      )
    )
    .filter(Boolean)

  const tripCountryIds = [
    ...new Set(
      tripCities.map(city => String(city.country_id))
    )
  ]

  const tripCountries = countries.filter(country =>
    tripCountryIds.includes(String(country.id))
  )

  const firstCity = tripCities[0]

  const firstCountry = countries.find(
    country =>
      String(country.id) === String(firstCity?.country_id)
  )

  const mainPhoto =
    firstCity?.photo ||
    firstCountry?.photo ||
    null

  return (
    <div className="trip-details">

      {/* Документ для печати */}

      <section className="td-pdf-document">

        <header className="td-pdf-header">

          <div className="td-pdf-brand">
            TravelBook
          </div>

          <h1>{trip.title}</h1>

          <p>
            {statuses[trip.status]}
          </p>

          <p>
            {tripCities
              .map(city => city.name)
              .join(' · ')}
          </p>

        </header>

        {mainPhoto && (
          <div className="td-pdf-hero">

            <img
              src={getPhotoUrl(mainPhoto)}
              alt={trip.title}
            />

            <p className="td-photo-credit">
              Фото: {mainPhoto.author}

              {mainPhoto.credit && (
                <> · {mainPhoto.credit}</>
              )}

              {' · '}

              <a href={mainPhoto.license_url}>
                {mainPhoto.license_code}
              </a>

              {' · '}

              <a href={mainPhoto.source_url}>
                Источник
              </a>
            </p>

          </div>
        )}

        <section className="td-pdf-section">

          <h2>Информация о путешествии</h2>

          <div className="td-pdf-stats">

            <div className="td-pdf-stat">
              <span>Дата начала</span>

              <strong>
                {formatDate(trip.start_date)}
              </strong>
            </div>

            <div className="td-pdf-stat">
              <span>Дата окончания</span>

              <strong>
                {formatDate(trip.end_date)}
              </strong>
            </div>

            <div className="td-pdf-stat">
              <span>Бюджет</span>

              <strong>
                {formatBudget(
                  trip.budget,
                  trip.currency
                )}
              </strong>
            </div>

            <div className="td-pdf-stat">
              <span>Города</span>

              <strong>
                {tripCityIds.length}
              </strong>
            </div>

          </div>

        </section>

        <section className="td-pdf-section">

          <h2>О путешествии</h2>

          <p>
            {trip.description ||
              'Описание пока не добавлено.'}
          </p>

        </section>

        <section className="td-pdf-section">

          <h2>Города путешествия</h2>

          {tripCities.length === 0 ? (
            <p>
              Информация о городах пока недоступна.
            </p>
          ) : (
            <div className="td-pdf-cities">

              {tripCities.map(city => {
                const country = countries.find(
                  item =>
                    String(item.id) ===
                    String(city.country_id)
                )

                const photo =
                  city.photo || country?.photo

                return (
                  <article
                    className="td-pdf-city"
                    key={city.id}
                  >

                    {photo?.content_url && (
                      <div>

                        <img
                          src={getPhotoUrl(photo)}
                          alt={city.name}
                        />

                        <p className="td-photo-credit">
                          Фото: {photo.author}

                          {photo.credit && (
                            <> · {photo.credit}</>
                          )}

                          {' · '}

                          <a href={photo.license_url}>
                            {photo.license_code}
                          </a>

                          {' · '}

                          <a href={photo.source_url}>
                            Источник
                          </a>
                        </p>

                      </div>
                    )}

                    <div>

                      <h3>{city.name}</h3>

                      <p className="td-pdf-city-country">
                        {country?.name ||
                          'Страна не указана'}
                      </p>

                      <p>
                        {city.description ||
                          'Описание пока не добавлено.'}
                      </p>

                    </div>

                  </article>
                )
              })}

            </div>
          )}

        </section>

        {/* Личные фотографии в печатной версии */}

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
                      alt={
                        photo.caption ||
                        'Фотография путешествия'
                      }
                    />

                    {photo.caption && (
                      <figcaption>
                        {photo.caption}
                      </figcaption>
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

      {/* Возвращение к списку путешествий */}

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
              type="button"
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
              type="button"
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

      {/* Форма редактирования */}

      {editing && canEdit && (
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

      {/* Ошибки действий */}

      {actionError && (
        <div className="auth-error" role="alert">
          {actionError}
        </div>
      )}

      {catalogError && (
        <p className="td-warning">
          {catalogError}
        </p>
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
              {formatBudget(
                trip.budget,
                trip.currency
              )}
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
                    String(country.id) ===
                    String(city.country_id)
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

      {/* Обратный отсчёт.
          Доступен всем участникам. */}

      {canViewTripFeatures && (
        <TripCountdown
          key={`${trip.id}:${trip.status}:${trip.start_date}`}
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
          {trip.description ||
            'Описание пока не добавлено.'}
        </p>

      </section>

      {/* Галерея фотографий.
          Доступна только владельцу. */}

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
                Нажми «Редактировать», чтобы
                загрузить первые фотографии.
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

      {/* План путешествия и список вещей.
          Владелец и редактор могут изменять.
          Наблюдатель может просматривать. */}

      {canViewTripFeatures && (
        <TripOrganizer
          key={`organizer-${id}-${trip.access_role}`}
          token={token}
          tripId={id}
          startDate={trip.start_date}
          cityIds={trip.city_ids || []}
          canEdit={canEditTripFeatures}
        />
      )}

      {/* Фактические расходы.
          Владелец и редактор могут изменять.
          Наблюдатель может просматривать. */}

      {canViewTripFeatures && (
        <TripExpenses
          key={`expenses-${id}-${trip.access_role}`}
          token={token}
          tripId={id}
          canEdit={canEditTripFeatures}
        />
      )}

      {/* Участники путешествия */}

      <TripMembers
        key={`members-${id}-${trip.access_role}`}
        token={token}
        tripId={id}
        accessRole={trip.access_role}
      />

      {/* Карта путешествия */}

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
                String(item.id) ===
                String(city.country_id)
            )

            return (
              <article
                className="td-city"
                key={city.id}
              >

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

                    {country?.name ||
                      'Страна не указана'}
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
          <p>
            Информация о городах пока недоступна.
          </p>
        )}

      </section>

    </div>
  )
}

export default TripDetails