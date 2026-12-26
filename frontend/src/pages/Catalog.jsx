
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import AttractionReviews from '../components/AttractionReviews'

import {
  Globe,
  Building2,
  MapPin,
  Search,
  Compass,
  ArrowRight,
  Star,
  Heart,
  X
} from 'lucide-react'

import {
  getCountries,
  getCities
} from '../api/catalog'

import {
  getFavorites,
  addFavorite,
  removeFavorite
} from '../api/favorites'

import { API_URL, request } from '../api/client'
import useCursorCatalog from '../hooks/useCursorCatalog'
import './Catalog.css'

const tabs = [
  { value: 'countries', label: 'Страны', icon: Globe },
  { value: 'cities', label: 'Города', icon: Building2 },
  {
    value: 'attractions',
    label: 'Достопримечательности',
    icon: MapPin
  }
]

function CatalogPhoto({ photo, name }) {
  const [failed, setFailed] = useState(false)

  return (
    <>
      <div className="catalog-cover">
        <Compass size={50} />

        {photo?.content_url && !failed && (
          <img
            src={`${API_URL.replace(/\/$/, '')}/${photo.content_url.replace(/^\//, '')}`}
            alt={name}
            loading="lazy"
            onError={() => setFailed(true)}
          />
        )}
      </div>

      {photo?.content_url && !failed && (
        <div className="catalog-photo-credit">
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

function Catalog({ token, profile }) {
  const navigate = useNavigate()

  const [tab, setTab] = useState('countries')
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])

  const [search, setSearch] = useState('')
  const [countryId, setCountryId] = useState('')
  const [cityId, setCityId] = useState('')
  const [selected, setSelected] = useState(null)

  const [referenceError, setReferenceError] = useState('')
  const filters = {
    q: search.trim(),
    ...(tab !== 'countries' && { country_id: countryId }),
    ...(tab === 'attractions' && { city_id: cityId, search_details: true }),
  }
  const { items, nextCursor, loading, error, sentinel, retry, updateItem } =
    useCursorCatalog(tab, filters)

  // Избранное

  const [favoriteIds, setFavoriteIds] = useState([])
  const [favoritesLoading, setFavoritesLoading] = useState(Boolean(token))
  const [favoritesReady, setFavoritesReady] = useState(false)
  const [favoritesError, setFavoritesError] = useState('')
  const [favoriteBusy, setFavoriteBusy] = useState(null)
  const [favoritesReload, setFavoritesReload] = useState(0)

  // Только справочники для фильтров и подписей; сами карточки идут по курсору.
  useEffect(() => {
    if (tab === 'countries') return
    const controller = new AbortController()
    Promise.all([
      getCountries(controller.signal),
      tab === 'attractions' ? getCities(undefined, controller.signal) : Promise.resolve([])
    ])
      .then(([countryData, cityData]) => {
        if (controller.signal.aborted) return
        setCountries(countryData)
        setCities(cityData)
        setReferenceError('')
      })
      .catch(() => {
        if (!controller.signal.aborted) setReferenceError('Не удалось загрузить справочники фильтров.')
      })
    return () => controller.abort()
  }, [tab])

  // Загружаем избранное пользователя

  useEffect(() => {
    let active = true

    if (!token) return

    getFavorites(token)
      .then(items => {
        if (!active) return

        setFavoriteIds(
          items.map(item =>
            String(item.attraction.id)
          )
        )

        setFavoritesReady(true)
        setFavoritesError('')
      })
      .catch(err => {
        if (!active) return

        setFavoritesError(
          err.status === 404 || err.status === 405
            ? 'Избранное пока недоступно на сервере.'
            : err.message ||
            'Не удалось загрузить избранное'
        )
      })
      .finally(() => {
        if (active) {
          setFavoritesLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, favoritesReload])

  // Добавление и удаление из избранного

  async function toggleFavorite(attractionId) {
    if (!token) {
      navigate('/login')
      return
    }

    if (
      favoriteBusy !== null ||
      favoritesLoading ||
      !favoritesReady
    ) return

    const id = String(attractionId)

    setFavoriteBusy(id)
    setFavoritesError('')

    try {
      if (favoriteIds.includes(id)) {
        await removeFavorite(token, id)

        setFavoriteIds(prev =>
          prev.filter(item => item !== id)
        )
      } else {
        await addFavorite(token, id)

        setFavoriteIds(prev =>
          [...new Set([...prev, id])]
        )
      }
    } catch (err) {
      setFavoritesError(
        err.message ||
        'Не удалось изменить избранное'
      )
    } finally {
      setFavoriteBusy(null)
    }
  }

  async function refreshAttraction(attractionId) {
    try {
      const updated = await request(
        `/attractions/${attractionId}`
      )

      updateItem(updated)

      setSelected(prev =>
        prev?.type === 'attractions' &&
          String(prev.item.id) === String(attractionId)
          ? { ...prev, item: updated }
          : prev
      )
    } catch (err) {
      console.error('Ошибка обновления рейтинга:', err)
    }
  }

  // Получаем название города и страны

  function getCity(id) {
    return cities.find(
      city => String(city.id) === String(id)
    )
  }

  function getCountry(id) {
    return countries.find(
      country => String(country.id) === String(id)
    )
  }

  function getLocation(item, type) {
    if (type === 'cities') {
      return getCountry(item.country_id)?.name || ''
    }

    if (type === 'attractions') {
      const city = getCity(item.city_id)
      const country = getCountry(city?.country_id)

      return [city?.name, country?.name]
        .filter(Boolean)
        .join(', ')
    }

    return ''
  }

  // Переключение вкладок

  function changeTab(value) {
    setTab(value)
    setSearch('')
    setCountryId('')
    setCityId('')
    setSelected(null)
  }

  // Переход от страны к городам

  function openCountryCities(id) {
    setTab('cities')
    setCountryId(String(id))
    setCityId('')
    setSearch('')
    setSelected(null)
  }

  // Переход от города к достопримечательностям

  function openCityAttractions(city) {
    setTab('attractions')
    setCountryId(String(city.country_id))
    setCityId(String(city.id))
    setSearch('')
    setSelected(null)
  }

  function resetFilters() {
    setSearch('')
    setCountryId('')
    setCityId('')
  }

  const sortedCountries = [...countries].sort(
    (a, b) => a.name.localeCompare(b.name, 'ru')
  )

  const availableCities = cities
    .filter(city =>
      !countryId ||
      String(city.country_id) === String(countryId)
    )
    .sort((a, b) =>
      a.name.localeCompare(b.name, 'ru')
    )

  // Кнопка избранного

  function renderFavoriteButton(item) {
    const isFavorite = Boolean(token) &&
      favoriteIds.includes(String(item.id))

    return (
      <button
        type="button"
        className={`catalog-favorite-button ${isFavorite ? 'is-favorite' : ''
          }`}
        aria-pressed={isFavorite}
        aria-label={
          isFavorite
            ? 'Удалить из избранного'
            : 'Добавить в избранное'
        }
        title={
          !token
            ? 'Войди в аккаунт'
            : !favoritesReady
              ? 'Избранное недоступно'
              : isFavorite
                ? 'Удалить из избранного'
                : 'Добавить в избранное'
        }
        disabled={
          Boolean(token) && (
            favoritesLoading ||
            !favoritesReady ||
            favoriteBusy !== null
          )
        }
        onClick={() => toggleFavorite(item.id)}
      >
        <Heart size={23} />
      </button>
    )
  }

  return (
    <div className="catalog-page">

      <div className="page-header">
        <div>
          <h1>Каталог мест</h1>
          <p>
            Открой новые страны, города и удивительные места
          </p>
        </div>
      </div>

      <div className="catalog-banner">
        <div>
          <span>Мир ждёт тебя</span>

          <h2>Куда отправимся?</h2>

          <p>
            Найди вдохновение для следующего путешествия.
          </p>
        </div>

        <Globe size={100} strokeWidth={1} />
      </div>

      {/* Вкладки */}

      <div className="catalog-tabs">

        {tabs.map(({ value, label, icon: Icon }) => (
          <button
            key={value}
            className={`catalog-tab ${tab === value ? 'active' : ''
              }`}
            onClick={() => changeTab(value)}
          >
            <Icon size={20} />

            {label}

          </button>
        ))}

      </div>

      {/* Поиск и фильтры */}

      <div className="catalog-toolbar">

        <div className="catalog-search">
          <Search size={21} />

          <input
            type="search"
            value={search}
            maxLength={120}
            placeholder="Найти интересное место..."
            onChange={event => setSearch(event.target.value)}
          />
        </div>

        {tab !== 'countries' && (
          <select
            aria-label="Страна"
            value={countryId}
            onChange={event => {
              setCountryId(event.target.value)
              setCityId('')
            }}
          >
            <option value="">Все страны</option>

            {sortedCountries.map(country => (
              <option
                key={country.id}
                value={country.id}
              >
                {country.name}
              </option>
            ))}

          </select>
        )}

        {tab === 'attractions' && (
          <select
            aria-label="Город"
            value={cityId}
            onChange={event => {
              setCityId(event.target.value)
            }}
          >
            <option value="">Все города</option>

            {availableCities.map(city => (
              <option
                key={city.id}
                value={city.id}
              >
                {city.name}
              </option>
            ))}

          </select>
        )}

      </div>

      {/* Ошибки избранного */}

      {tab === 'attractions' && favoritesError && (
        <div
          className="catalog-favorites-notice"
          role="alert"
        >
          <Heart size={20} />

          <span>{favoritesError}</span>

          <button
            type="button"
            disabled={
              favoriteBusy !== null ||
              favoritesLoading
            }
            onClick={() => {
              setFavoritesLoading(true)
              setFavoritesReload(prev => prev + 1)
            }}
          >
            Повторить
          </button>

        </div>
      )}

      {tab !== 'countries' && referenceError && <p role="alert">{referenceError}</p>}

      {/* Каталог */}

      {loading && items.length === 0 ? (
        <div className="catalog-empty">
          <Compass size={45} />

          <p>Загружаем каталог...</p>
        </div>
      ) : error && items.length === 0 ? (
        <div className="catalog-empty">

          <h2>Ошибка загрузки</h2>

          <p>{error}</p>

          <button
            className="catalog-primary"
            onClick={retry}
          >
            Повторить
          </button>

        </div>
      ) : (
        <>

          <div className="catalog-results">

            <span>
              Загружено: {items.length}
            </span>

            {(search || countryId || cityId) && (
              <button onClick={resetFilters}>
                Сбросить фильтры
              </button>
            )}

          </div>

          {items.length === 0 ? (
            <div className="catalog-empty">

              <Search size={45} />

              <h2>Ничего не найдено</h2>

              <p>
                В каталоге пока нет подходящих мест.
                Попробуй изменить параметры поиска.
              </p>

              <button
                className="catalog-primary"
                onClick={resetFilters}
              >
                Сбросить фильтры
              </button>

            </div>
          ) : (
            <div className="catalog-grid">

              {items.map(item => (
                  <article
                    className="catalog-card"
                    key={`${tab}-${item.id}`}
                  >

                    <CatalogPhoto
                      key={
                        item.photo?.content_url ||
                        item.id
                      }
                      photo={item.photo}
                      name={item.name}
                    />

                    <div className="catalog-content">

                      <div className="catalog-card-heading">

                        <h2>{item.name}</h2>

                        {tab === 'attractions' &&
                          renderFavoriteButton(item)}

                      </div>

                      {getLocation(item, tab) && (
                        <div className="catalog-location">

                          <MapPin size={16} />

                          {getLocation(item, tab)}

                        </div>
                      )}

                      <p className="catalog-description">
                        {item.description ||
                          'Описание пока не добавлено'}
                      </p>

                      {tab === 'attractions' &&
                        Number(item.review_count) > 0 &&
                        item.average_rating != null && (
                          <div className="catalog-rating">

                            <Star size={16} />

                            {Number(
                              item.average_rating
                            ).toFixed(1)}

                            {' · '}

                            Отзывов: {item.review_count}

                          </div>
                        )}

                      <button
                        className="catalog-details-button"
                        onClick={() =>
                          setSelected({
                            item,
                            type: tab
                          })
                        }
                      >
                        Подробнее

                        <ArrowRight size={17} />
                      </button>

                      {tab === 'countries' && (
                        <button
                          className="catalog-primary"
                          onClick={() =>
                            openCountryCities(item.id)
                          }
                        >
                          Смотреть города

                          <ArrowRight size={17} />
                        </button>
                      )}

                      {tab === 'cities' && (
                        <button
                          className="catalog-primary"
                          onClick={() =>
                            openCityAttractions(item)
                          }
                        >
                          Достопримечательности

                          <ArrowRight size={17} />
                        </button>
                      )}

                    </div>

                  </article>
                ))}

            </div>
          )}

          {items.length > 0 && (
            <div className="catalog-more" aria-live="polite">
              {loading && <p>Загружаем следующие места...</p>}
              {error && (
                <>
                  <p role="alert">{error}</p>
                  <button className="catalog-primary" onClick={retry}>Повторить</button>
                </>
              )}
              {!loading && !error && nextCursor == null && <p>Все места загружены</p>}
            </div>
          )}

        </>
      )}

      <div ref={sentinel} aria-hidden="true" style={{ height: 1 }} />

      {/* Подробная карточка */}

      {selected && (
        <div
          className="catalog-modal-overlay"
          onClick={() => setSelected(null)}
        >

          <div
            className="catalog-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="catalog-modal-title"
            onClick={event => event.stopPropagation()}
          >

            <button
              className="catalog-modal-close"
              aria-label="Закрыть"
              onClick={() => setSelected(null)}
            >
              <X size={23} />
            </button>

            <CatalogPhoto
              key={selected.item.id}
              photo={selected.item.photo}
              name={selected.item.name}
            />

            <div className="catalog-modal-content">

              <div className="catalog-card-heading">

                <h2 id="catalog-modal-title">
                  {selected.item.name}
                </h2>

                {selected.type === 'attractions' &&
                  renderFavoriteButton(selected.item)}

              </div>

              {selected.type === 'attractions' &&
                favoritesError && (
                  <p role="alert">
                    {favoritesError}
                  </p>
                )}

              {getLocation(
                selected.item,
                selected.type
              ) && (
                  <div className="catalog-location">

                    <MapPin size={18} />

                    {getLocation(
                      selected.item,
                      selected.type
                    )}

                  </div>
                )}

              <h3>Описание</h3>

              <p>
                {selected.item.description ||
                  'Описание пока не добавлено'}
              </p>

              {selected.item.address && (
                <>
                  <h3>Адрес</h3>
                  <p>{selected.item.address}</p>
                </>
              )}

              {selected.item.region && (
                <>
                  <h3>Регион</h3>
                  <p>{selected.item.region}</p>
                </>
              )}

              {selected.item.coordinates?.latitude != null &&
                selected.item.coordinates?.longitude != null && (
                  <>
                    <h3>Координаты</h3>

                    <p>
                      {selected.item.coordinates.latitude}
                      {', '}
                      {selected.item.coordinates.longitude}
                    </p>
                  </>
                )}

              {selected.type === 'attractions' && (
                <AttractionReviews
                  key={selected.item.id}
                  key={selected.item.id}
                  token={token}
                  profile={profile}
                  attractionId={selected.item.id}
                  onChanged={refreshAttraction}
                />
              )}

              {selected.type === 'countries' && (
                <button
                  className="catalog-primary"
                  onClick={() =>
                    openCountryCities(selected.item.id)
                  }
                >
                  Смотреть города

                  <ArrowRight size={18} />
                </button>
              )}

              {selected.type === 'cities' && (
                <button
                  className="catalog-primary"
                  onClick={() =>
                    openCityAttractions(selected.item)
                  }
                >
                  Смотреть достопримечательности

                  <ArrowRight size={18} />
                </button>
              )}

            </div>

          </div>

        </div>
      )}

    </div>
  )
}

export default Catalog
