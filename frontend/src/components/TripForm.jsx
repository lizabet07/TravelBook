import { useState, useEffect } from 'react'
import { X, Plane, MapPin } from 'lucide-react'
import { getCountries, getCities } from '../api/catalog'
import './TripForm.css'
import { createTrip, updateTrip, getTripForEdit } from '../api/trips'

function TripForm({ onClose, token, onSaved, initialTrip, etag }) {
  const isEditing = !!initialTrip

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
  const [conflict, setConflict] = useState(null)
  const [saving, setSaving] = useState(false)

  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])
  const [countryId, setCountryId] = useState('')
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [catalogError, setCatalogError] = useState('')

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

  const availableCities = cities.filter(
    city => city.country_id === countryId
  )

  function addCity(cityId) {
    if (!cityId) return

    setForm(prev => ({
      ...prev,
      city_ids: [...new Set([...prev.city_ids, cityId])]
    }))

    setError('')
  }

  function removeCity(cityId) {
    setForm(prev => ({
      ...prev,
      city_ids: prev.city_ids.filter(id => id !== cityId)
    }))
  }


  function handleChange(event) {
    const { name, value } = event.target

    setForm(prev => ({
      ...prev,
      [name]: value
    }))

    setError('')
  }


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
      setError('Дата окончания не может быть раньше даты начала')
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
      const trip = isEditing
        ? await updateTrip(token, initialTrip.id, data, etag)
        : await createTrip(token, data)

      onSaved(trip)
    } catch (err) {
      if (err.status === 401) {
        setError('Сессия истекла. Войди в аккаунт снова.')
      } else if (err.status === 412 || err.status === 428) {
        try {
          const latest = await getTripForEdit(token, initialTrip.id)
          setConflict(latest.data)
          setError('Путешествие изменилось. Сверь новые данные со своим черновиком.')
        } catch {
          setError('Не удалось получить актуальную версию путешествия.')
        }
      } else if (err.status === 422) {
        setError('Проверь правильность введённых данных.')
      } else {
        setError(err.message || 'Не удалось создать путешествие')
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


          <div className="trip-form-row">

            <label>
              Страна

              <select
                value={countryId}
                onChange={e => setCountryId(e.target.value)}
                disabled={catalogLoading || !!catalogError}
              >
                <option value="">
                  {catalogLoading
                    ? 'Загрузка стран...'
                    : 'Выбери страну'}
                </option>

                {countries.map(country => (
                  <option key={country.id} value={country.id}>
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
                <option value="">Выбери город</option>

                {availableCities
                  .filter(city => !form.city_ids.includes(city.id))
                  .map(city => (
                    <option key={city.id} value={city.id}>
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

          {countryId && availableCities.length === 0 && (
            <div className="trip-form-note">
              <MapPin size={17} />
              В каталоге пока нет городов этой страны
            </div>
          )}

          {form.city_ids.length > 0 && (
            <div className="selected-cities">

              <span>Города путешествия:</span>

              <div className="selected-cities-list">

                {form.city_ids.map(id => {
                  const city = cities.find(item => item.id === id)

                  return (
                    <div className="selected-city" key={id}>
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

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          {conflict && (
            <div className="trip-form-note">
              <div>
                <strong>Актуальная версия путешествия:</strong>
                <p>{conflict.title}</p>
                <p>Описание: {conflict.description || 'Нет'}</p>
                <p>Статус: {conflict.status}</p>
                <p>Начало: {conflict.start_date || 'Не указано'}</p>
                <p>Окончание: {conflict.end_date || 'Не указано'}</p>
                <p>Бюджет: {conflict.budget} {conflict.currency}</p>
                <p>Города: {conflict.city_ids.map(id =>
                  cities.find(city => city.id === id)?.name || id
                ).join(', ')}</p>
                <p>Сохрани нужные изменения отдельно и открой форму заново.</p>
              </div>
            </div>
          )}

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
              disabled={saving || catalogLoading || !!catalogError || !!conflict}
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
