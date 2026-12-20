
import { useState, useEffect } from 'react'
import { X, Plane, MapPin } from 'lucide-react'

import { getCountries, getCities } from '../api/catalog'

import {
  createTrip,
  updateTrip,
  getTripForEdit
} from '../api/trips'

import {
  getTripPhotos,
  uploadTripPhoto,
  getTripPhotoContent,
  deleteTripPhoto
} from '../api/photos'

import './TripForm.css'

function TripForm({
  onClose,
  token,
  onSaved,
  initialTrip,
  etag
}) {
  const isEditing = !!initialTrip
  const canManagePhotos =
    !isEditing || initialTrip?.access_role === 'owner'

  const [form, setForm] = useState({
    title: initialTrip?.title || '',
    description: initialTrip?.description || '',
    status: initialTrip?.status || 'planned',
    start_date: initialTrip?.start_date || '',
    end_date: initialTrip?.end_date || '',
    budget: initialTrip?.budget ?? '',
    currency: initialTrip?.currency || 'RUB',
    city_ids: [...(initialTrip?.city_ids || [])]
  })

  const [error, setError] = useState('')

  // Фотографии
  const [photos, setPhotos] = useState([])
  const [selectedPhotos, setSelectedPhotos] = useState([])
  const [photoUrls, setPhotoUrls] = useState({})
  const [photoLoadErrors, setPhotoLoadErrors] = useState({})
  const [photoCaption, setPhotoCaption] = useState('')
  const [photosLoading, setPhotosLoading] = useState(false)
  const [photoError, setPhotoError] = useState('')
  const [pendingSavedTrip, setPendingSavedTrip] = useState(null)

  const [conflict, setConflict] = useState(null)
  const [saving, setSaving] = useState(false)

  // Каталог
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])
  const [countryId, setCountryId] = useState('')
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [catalogError, setCatalogError] = useState('')

  const tripId = initialTrip?.id ?? pendingSavedTrip?.id

  // Загрузка стран и городов
  useEffect(() => {
    let active = true

    Promise.all([
      getCountries(),
      getCities()
    ])
      .then(([countryData, cityData]) => {
        if (!active) return

        setCountries(
          countryData.sort((a, b) =>
            a.name.localeCompare(b.name, 'ru')
          )
        )

        setCities(
          cityData.sort((a, b) =>
            a.name.localeCompare(b.name, 'ru')
          )
        )
      })
      .catch(() => {
        if (active) {
          setCatalogError('Не удалось загрузить каталог')
        }
      })
      .finally(() => {
        if (active) {
          setCatalogLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  // Загрузка списка фотографий путешествия
  useEffect(() => {
    let active = true

    if (!canManagePhotos || !tripId || !token) {
      setPhotos([])
      setPhotosLoading(false)

      return () => {
        active = false
      }
    }

    setPhotosLoading(true)

    getTripPhotos(token, tripId)
      .then(result => {
        if (active) {
          setPhotos(result.items || [])
          setPhotoError('')
        }
      })
      .catch(err => {
        if (active) {
          setPhotoError(
            err.message || 'Не удалось загрузить фотографии'
          )
        }
      })
      .finally(() => {
        if (active) {
          setPhotosLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [tripId, token, canManagePhotos])

  // Загрузка самих изображений с авторизацией
  useEffect(() => {
    let active = true
    const objectUrls = []

    setPhotoUrls({})
    setPhotoLoadErrors({})

    if (
      !canManagePhotos ||
      !tripId ||
      !token ||
      photos.length === 0
    ) {
      return () => {
        active = false
      }
    }

    async function loadPhoto(photo) {
      try {
        const blob = await getTripPhotoContent(
          token,
          tripId,
          photo.id
        )

        if (!active) return

        const objectUrl = URL.createObjectURL(blob)

        objectUrls.push(objectUrl)

        setPhotoUrls(prev => ({
          ...prev,
          [photo.id]: objectUrl
        }))

      } catch (err) {
        console.error(
          'Ошибка загрузки фотографии:',
          photo.id,
          err
        )

        if (active) {
          setPhotoLoadErrors(prev => ({
            ...prev,
            [photo.id]:
              err.message || 'Не удалось загрузить фотографию'
          }))
        }
      }
    }

    photos.forEach(photo => {
      loadPhoto(photo)
    })

    // Освобождаем временные ссылки
    return () => {
      active = false

      objectUrls.forEach(url => {
        URL.revokeObjectURL(url)
      })
    }
  }, [photos, token, tripId, canManagePhotos])

  // Города выбранной страны
  const availableCities = cities.filter(
    city =>
      String(city.country_id) === String(countryId)
  )

  // Добавление города
  function addCity(cityId) {
    if (!cityId) return

    const normalizedId = /^\d+$/.test(String(cityId))
      ? Number(cityId)
      : cityId

    setForm(prev => ({
      ...prev,
      city_ids: prev.city_ids.some(
        id => String(id) === String(normalizedId)
      )
        ? prev.city_ids
        : [...prev.city_ids, normalizedId]
    }))

    setError('')
  }

  // Удаление города
  function removeCity(cityId) {
    setForm(prev => ({
      ...prev,
      city_ids: prev.city_ids.filter(
        id => String(id) !== String(cityId)
      )
    }))
  }

  // Выбор фотографий
  function handlePhotoSelect(event) {
    if (!canManagePhotos) return
    const files = Array.from(event.target.files || [])

    const allowedTypes = [
      'image/jpeg',
      'image/png',
      'image/webp'
    ]

    const validImages = files.filter(file =>
      allowedTypes.includes(file.type) &&
      file.size <= 10 * 1024 * 1024
    )

    if (validImages.length !== files.length) {
      setPhotoError(
        'Разрешены JPEG, PNG и WebP размером до 10 МБ'
      )
    } else {
      setPhotoError('')
    }

    setSelectedPhotos(prev => [
      ...prev,
      ...validImages
    ])

    event.target.value = ''
  }

  // Удаление выбранной фотографии до загрузки
  function removeSelectedPhoto(index) {
    setSelectedPhotos(prev =>
      prev.filter((_, i) => i !== index)
    )
  }

  // Удаление фотографии с сервера
  async function handleDeletePhoto(photoId) {
    if (!canManagePhotos || !tripId || !token) return

    try {
      await deleteTripPhoto(
        token,
        tripId,
        photoId
      )

      setPhotos(prev =>
        prev.filter(photo => photo.id !== photoId)
      )

      setPhotoError('')

    } catch (err) {
      setPhotoError(
        err.message || 'Не удалось удалить фотографию'
      )
    }
  }

  // Загрузка выбранных фотографий
  async function uploadSelectedPhotos(currentTripId) {
    if (!canManagePhotos) return
    const files = [...selectedPhotos]

    for (const file of files) {
      await uploadTripPhoto(
        token,
        currentTripId,
        file,
        photoCaption
      )

      setSelectedPhotos(prev =>
        prev.filter(item => item !== file)
      )
    }

    // Обновляем список фотографий
    const result = await getTripPhotos(
      token,
      currentTripId
    )

    setPhotos(result.items || [])
    setPhotoError('')
  }

  // Изменение полей формы
  function handleChange(event) {
    const { name, value } = event.target

    setForm(prev => ({
      ...prev,
      [name]: value
    }))

    setError('')
  }

  // Сохранение путешествия
  async function handleSubmit(event) {
    event.preventDefault()

    if (saving) return

    setError('')

    if (!form.title.trim()) {
      setError('Введи название путешествия')
      return
    }

    if (form.city_ids.length === 0) {
      setError('Выбери хотя бы один город')
      return
    }

    if (
      form.status !== 'wishlist' &&
      (!form.start_date || !form.end_date)
    ) {
      setError('Укажи даты путешествия')
      return
    }

    if (
      form.start_date &&
      form.end_date &&
      form.end_date < form.start_date
    ) {
      setError(
        'Дата окончания не может быть раньше даты начала'
      )
      return
    }

    if (
      form.budget !== '' &&
      (
        !Number.isFinite(Number(form.budget)) ||
        Number(form.budget) < 0 ||
        Number(form.budget) > 9999999999.99
      )
    ) {
      setError('Укажи корректный бюджет')
      return
    }

    const data = {
      title: form.title.trim(),
      description: form.description.trim() || null,
      status: form.status,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
      budget: form.budget === ''
        ? null
        : Number(form.budget).toFixed(2),
      currency: form.currency,
      city_ids: form.city_ids
    }

    setSaving(true)

    try {
      // Сначала сохраняем путешествие
      let trip = pendingSavedTrip

      if (!trip) {
        trip = isEditing
          ? await updateTrip(
            token,
            initialTrip.id,
            data,
            etag
          )
          : await createTrip(token, data)

        setPendingSavedTrip(trip)
      }

      // Затем загружаем фотографии
      if (canManagePhotos && selectedPhotos.length > 0) {
        await uploadSelectedPhotos(trip.id)
      }

      setPendingSavedTrip(null)
      setPhotoError('')

      onSaved(trip)

    } catch (err) {
      if (err.status === 401) {
        setError(
          'Сессия истекла. Войди в аккаунт снова.'
        )

      } else if (
        (err.status === 412 || err.status === 428) &&
        isEditing &&
        !pendingSavedTrip
      ) {
        try {
          const latest = await getTripForEdit(
            token,
            initialTrip.id
          )

          setConflict(latest.data)

          setError(
            'Путешествие изменилось. Сверь новые данные со своим черновиком.'
          )

        } catch {
          setError(
            'Не удалось получить актуальную версию путешествия.'
          )
        }

      } else if (err.status === 422) {
        setError(
          'Проверь правильность введённых данных.'
        )

      } else {
        setPhotoError(
          selectedPhotos.length > 0
            ? err.message || 'Не удалось загрузить фотографии'
            : ''
        )

        if (selectedPhotos.length === 0) {
          setError(
            err.message || 'Не удалось сохранить путешествие'
          )
        }
      }

    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className="trip-modal-overlay"
      onClick={saving ? undefined : onClose}
    >
      <section
        className="trip-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="trip-form-title"
        onClick={event => event.stopPropagation()}
      >

        <div className="trip-modal-header">

          <div className="trip-modal-icon">
            <Plane size={25} />
          </div>

          <button
            type="button"
            className="trip-close"
            aria-label="Закрыть форму"
            onClick={saving ? undefined : onClose}
          >
            <X size={24} />
          </button>

        </div>

        <h2 id="trip-form-title">
          {isEditing
            ? 'Редактирование путешествия'
            : 'Новое путешествие'}
        </h2>

        <p className="trip-modal-subtitle">
          Начни планировать своё следующее приключение
        </p>

        <form
          className="trip-form"
          onSubmit={handleSubmit}
        >

          {/* Название */}

          <label>
            Название путешествия *

            <input
              name="title"
              value={form.title}
              onChange={handleChange}
              placeholder="Например, итальянские каникулы"
              required
            />
          </label>

          {/* Страна и город */}

          <div className="trip-form-row">

            <label>
              Страна

              <select
                value={countryId}
                onChange={e => setCountryId(e.target.value)}
                disabled={
                  catalogLoading || !!catalogError
                }
              >
                <option value="">
                  {catalogLoading
                    ? 'Загрузка стран...'
                    : 'Выбери страну'}
                </option>

                {countries.map(country => (
                  <option
                    key={country.id}
                    value={country.id}
                  >
                    {country.name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Добавить город

              <select
                value=""
                onChange={e => addCity(e.target.value)}
                disabled={
                  !countryId ||
                  catalogLoading ||
                  !!catalogError ||
                  availableCities.length === 0
                }
              >
                <option value="">
                  Выбери город
                </option>

                {availableCities
                  .filter(city =>
                    !form.city_ids.some(
                      id => String(id) === String(city.id)
                    )
                  )
                  .map(city => (
                    <option
                      key={city.id}
                      value={city.id}
                    >
                      {city.name}
                    </option>
                  ))}
              </select>
            </label>

          </div>

          {catalogError && (
            <div className="auth-error" role="alert">
              {catalogError}
            </div>
          )}

          {countryId &&
            availableCities.length === 0 && (
              <div className="trip-form-note">
                <MapPin size={17} />
                В каталоге пока нет городов этой страны
              </div>
            )}

          {/* Выбранные города */}

          {form.city_ids.length > 0 && (
            <div className="selected-cities">

              <span>Города путешествия:</span>

              <div className="selected-cities-list">

                {form.city_ids.map(id => {
                  const city = cities.find(
                    item =>
                      String(item.id) === String(id)
                  )

                  return (
                    <div
                      className="selected-city"
                      key={id}
                    >
                      <MapPin size={15} />

                      {city?.name || id}

                      <button
                        type="button"
                        onClick={() => removeCity(id)}
                        aria-label={`Удалить ${city?.name || id}`}
                      >
                        <X size={15} />
                      </button>
                    </div>
                  )
                })}

              </div>

            </div>
          )}

          {/* Статус */}

          <label>
            Статус путешествия

            <select
              name="status"
              value={form.status}
              onChange={handleChange}
            >
              <option value="wishlist">
                Хочу посетить
              </option>

              <option value="planned">
                Запланировано
              </option>

              <option value="visited">
                Посещено
              </option>
            </select>
          </label>

          {/* Даты */}

          <div className="trip-form-row">

            <label>
              Дата начала

              <input
                type="date"
                name="start_date"
                value={form.start_date}
                onChange={handleChange}
              />
            </label>

            <label>
              Дата окончания

              <input
                type="date"
                name="end_date"
                value={form.end_date}
                min={form.start_date || undefined}
                onChange={handleChange}
              />
            </label>

          </div>

          {/* Бюджет */}

          <div className="trip-form-row">

            <label>
              Бюджет

              <input
                type="number"
                name="budget"
                value={form.budget}
                min="0"
                step="0.01"
                placeholder="50000"
                onChange={handleChange}
              />
            </label>

            <label>
              Валюта

              <select
                name="currency"
                value={form.currency}
                onChange={handleChange}
              >
                <option value="RUB">RUB — Рубль</option>
                <option value="EUR">EUR — Евро</option>
                <option value="USD">USD — Доллар</option>
                <option value="GBP">GBP — Фунт</option>
                <option value="JPY">JPY — Иена</option>
                <option value="NOK">NOK — Крона</option>
              </select>
            </label>

          </div>

          {/* Описание */}

          <label>
            Описание путешествия

            <textarea
              name="description"
              value={form.description}
              onChange={handleChange}
              placeholder="Расскажи о своих планах..."
              rows={4}
            />
          </label>

          {/* Фотографии путешествия */}

          {canManagePhotos && (
            <section className="trip-photos">

              <div className="trip-photos-header">
                <h3>Фотографии путешествия</h3>

                <p>
                  Сохрани лучшие моменты своей поездки
                </p>
              </div>

              {/* Выбор фотографий */}

              <label className="trip-photo-picker">
                <span>＋ Выбрать фотографии</span>

                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  multiple
                  onChange={handlePhotoSelect}
                />
              </label>

              {/* Выбранные фотографии */}

              {selectedPhotos.length > 0 && (
                <div className="trip-selected-photos">

                  <h4>Выбранные фотографии</h4>

                  {selectedPhotos.map((file, index) => (
                    <div
                      className="trip-selected-photo"
                      key={`${file.name}-${file.lastModified}-${index}`}
                    >
                      <span>{file.name}</span>

                      <button
                        type="button"
                        disabled={saving}
                        onClick={() =>
                          removeSelectedPhoto(index)
                        }
                      >
                        Удалить
                      </button>
                    </div>
                  ))}

                  <label>
                    Подпись к фотографиям

                    <input
                      type="text"
                      value={photoCaption}
                      maxLength={240}
                      placeholder="Например, прогулка по Риму"
                      onChange={e =>
                        setPhotoCaption(e.target.value)
                      }
                    />
                  </label>

                </div>
              )}

              {/* Загрузка существующих фотографий */}

              {photosLoading && (
                <p>Загружаем фотографии...</p>
              )}

              {/* Галерея */}

              {photos.length > 0 && (
                <div className="trip-photos-grid">

                  {photos.map(photo => (
                    <div
                      className="trip-photo-card"
                      key={photo.id}
                    >

                      {photoUrls[photo.id] ? (
                        <img
                          src={photoUrls[photo.id]}
                          alt={
                            photo.caption ||
                            'Фото путешествия'
                          }
                        />
                      ) : (
                        <div className="trip-photo-loading">
                          {photoLoadErrors[photo.id] || (
                            'Загружаем фотографию...'
                          )}
                        </div>
                      )}

                      {photo.caption && (
                        <p>{photo.caption}</p>
                      )}

                      <button
                        type="button"
                        disabled={saving}
                        onClick={() =>
                          handleDeletePhoto(photo.id)
                        }
                      >
                        Удалить фотографию
                      </button>

                    </div>
                  ))}

                </div>
              )}

              {photoError && (
                <div className="auth-error" role="alert">
                  {photoError}
                </div>
              )}

            </section>
          )}

          {/* Общие ошибки */}

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          {/* Конфликт версий */}

          {conflict && (
            <div className="trip-form-note">

              <div>
                <strong>
                  Актуальная версия путешествия:
                </strong>

                <p>{conflict.title}</p>

                <p>
                  Описание: {conflict.description || 'Нет'}
                </p>

                <p>Статус: {conflict.status}</p>

                <p>
                  Начало: {conflict.start_date || 'Не указано'}
                </p>

                <p>
                  Окончание: {conflict.end_date || 'Не указано'}
                </p>

                <p>
                  Бюджет: {conflict.budget} {conflict.currency}
                </p>

                <p>
                  Города: {(conflict.city_ids || [])
                    .map(id =>
                      cities.find(
                        city =>
                          String(city.id) === String(id)
                      )?.name || id
                    )
                    .join(', ')}
                </p>

                <p>
                  Сохрани нужные изменения отдельно
                  и открой форму заново.
                </p>

              </div>

            </div>
          )}

          {/* Кнопки */}

          <div className="trip-form-actions">

            <button
              type="button"
              className="trip-cancel-button"
              onClick={saving ? undefined : onClose}
            >
              Отмена
            </button>

            <button
              type="submit"
              className="trip-save-button"
              disabled={
                saving ||
                catalogLoading ||
                !!catalogError ||
                !!conflict
              }
            >
              {saving
                ? 'Сохраняем...'
                : isEditing
                  ? 'Сохранить изменения'
                  : 'Создать путешествие'}
            </button>

          </div>

        </form>
      </section>
    </div>
  )
}

export default TripForm
