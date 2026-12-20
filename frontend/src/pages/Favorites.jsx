
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import {
  Heart,
  MapPin,
  Compass,
  Star,
  Search,
  Trash2,
  RefreshCw
} from 'lucide-react'

import {
  getFavorites,
  removeFavorite
} from '../api/favorites'

import { API_URL } from '../api/client'
import './Favorites.css'

function FavoritePhoto({ attraction }) {
  const [failed, setFailed] = useState(false)
  const photo = attraction.photo

  return (
    <>
      <div className="favorite-photo">
        <Compass size={48} />

        {photo?.content_url && !failed && (
          <img
            src={`${API_URL.replace(/\/$/, '')}/${photo.content_url.replace(/^\//, '')}`}
            alt={attraction.name}
            loading="lazy"
            onError={() => setFailed(true)}
          />
        )}
      </div>

      {photo?.content_url && !failed && (
        <div className="favorite-photo-credit">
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

function Favorites({ token }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(null)
  const [search, setSearch] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let active = true

    if (!token) {
      setItems([])
      setLoading(false)
      return
    }

    setLoading(true)
    setError('')

    getFavorites(token)
      .then(data => {
        if (active) {
          setItems(data)
        }
      })
      .catch(err => {
        if (active) {
          setError(
            err.status === 404 || err.status === 405
              ? 'Избранное пока недоступно на сервере.'
              : err.message ||
                'Не удалось загрузить избранное'
          )
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, reload])

  async function handleRemove(attractionId) {
    if (!token || busy !== null) return

    const id = String(attractionId)

    setBusy(id)
    setActionError('')

    try {
      await removeFavorite(token, id)

      setItems(prev =>
        prev.filter(item =>
          String(item.attraction.id) !== id
        )
      )
    } catch (err) {
      setActionError(
        err.message ||
        'Не удалось удалить место из избранного'
      )
    } finally {
      setBusy(null)
    }
  }

  const filteredItems = items.filter(item => {
    const attraction = item.attraction

    return [
      attraction.name,
      attraction.description,
      attraction.address
    ]
      .filter(Boolean)
      .join(' ')
      .toLocaleLowerCase('ru-RU')
      .includes(
        search.trim().toLocaleLowerCase('ru-RU')
      )
  })

  return (
    <div className="favorites-page">

      <div className="page-header">
        <div>
          <h1>Избранное</h1>
          <p>
            Сохраняй места, которые мечтаешь посетить
          </p>
        </div>
      </div>

      <div className="favorites-banner">

        <div>
          <span>Твоя коллекция вдохновения</span>

          <h2>Места, которые запали в сердце</h2>

          <p>
            Собирай идеи для будущих путешествий.
          </p>
        </div>

        <Heart size={78} strokeWidth={1.2} />

      </div>

      {!token ? (
        <div className="favorites-empty">

          <Heart size={50} />

          <h2>Твоя коллекция ждёт тебя</h2>

          <p>
            Войди в аккаунт, чтобы сохранять
            любимые достопримечательности.
          </p>

          <Link
            to="/login"
            className="favorites-primary"
          >
            Войти в аккаунт
          </Link>

        </div>
      ) : loading ? (
        <div className="favorites-empty">
          <Compass size={45} />
          <p>Загружаем избранное...</p>
        </div>
      ) : error ? (
        <div className="favorites-empty">

          <Heart size={45} />

          <h2>Избранное недоступно</h2>

          <p>{error}</p>

          <button
            className="favorites-primary"
            onClick={() =>
              setReload(prev => prev + 1)
            }
          >
            <RefreshCw size={17} />
            Повторить
          </button>

        </div>
      ) : items.length === 0 ? (
        <div className="favorites-empty">

          <Heart size={50} />

          <h2>Пока здесь пусто</h2>

          <p>
            Добавляй достопримечательности
            с помощью сердечек в каталоге.
          </p>

          <Link
            to="/places"
            className="favorites-primary"
          >
            Перейти в каталог
          </Link>

        </div>
      ) : (
        <>

          <div className="favorites-toolbar">

            <div className="favorites-search">

              <Search size={20} />

              <input
                type="search"
                placeholder="Поиск по избранному..."
                value={search}
                onChange={event =>
                  setSearch(event.target.value)
                }
              />

            </div>

            <span>
              Сохранено мест: {items.length}
            </span>

          </div>

          {actionError && (
            <p className="auth-error" role="alert">
              {actionError}
            </p>
          )}

          {filteredItems.length === 0 ? (
            <div className="favorites-empty">
              <Search size={45} />
              <h2>Ничего не найдено</h2>

              <button
                className="favorites-primary"
                onClick={() => setSearch('')}
              >
                Сбросить поиск
              </button>
            </div>
          ) : (
            <div className="favorites-grid">

              {filteredItems.map(item => {
                const attraction = item.attraction

                return (
                  <article
                    className="favorite-card"
                    key={attraction.id}
                  >

                    <FavoritePhoto
                      attraction={attraction}
                    />

                    <div className="favorite-content">

                      <div className="favorite-heading">

                        <h2>{attraction.name}</h2>

                        <Heart
                          size={23}
                          fill="#c76d6d"
                          color="#c76d6d"
                        />

                      </div>

                      {attraction.address && (
                        <div className="favorite-address">

                          <MapPin size={16} />

                          {attraction.address}

                        </div>
                      )}

                      <p>
                        {attraction.description ||
                          'Описание пока не добавлено'}
                      </p>

                      {attraction.average_rating != null &&
                        Number(attraction.review_count) > 0 && (
                          <div className="favorite-rating">

                            <Star
                              size={17}
                              fill="#dfb66f"
                            />

                            {Number(
                              attraction.average_rating
                            ).toFixed(1)}

                            {' · '}

                            Отзывов: {attraction.review_count}

                          </div>
                        )}

                      <button
                        className="favorite-remove"
                        disabled={busy !== null}
                        onClick={() =>
                          handleRemove(attraction.id)
                        }
                      >

                        <Trash2 size={17} />

                        {busy === String(attraction.id)
                          ? 'Удаляем...'
                          : 'Убрать из избранного'}

                      </button>

                    </div>

                  </article>
                )
              })}

            </div>
          )}

        </>
      )}

    </div>
  )
}

export default Favorites
