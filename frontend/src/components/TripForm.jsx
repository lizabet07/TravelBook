
import { useState } from 'react'
import { X, Plane, MapPin } from 'lucide-react'
import './TripForm.css'

function TripForm({ onClose }) {
  const [form, setForm] = useState({
    title: '',
    description: '',
    status: 'planned',
    start_date: '',
    end_date: '',
    budget: '',
    currency: 'RUB',
    city_ids: []
  })

  const [error, setError] = useState('')

  function handleChange(event) {
    const { name, value } = event.target

    setForm(prev => ({
      ...prev,
      [name]: value
    }))

    setError('')
  }

  function handleSubmit(event) {
    event.preventDefault()

    if (!form.title.trim()) {
      setError('Введи название путешествия')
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

    if (form.budget !== '' && Number(form.budget) < 0) {
      setError('Бюджет не может быть отрицательным')
      return
    }

    setError(
      'Сохранение станет доступно после подключения выбора городов.'
    )
  }

  return (
    <div
      className="trip-modal-overlay"
      onClick={onClose}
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
            onClick={onClose}
          >
            <X size={24} />
          </button>
        </div>

        <h2 id="trip-form-title">
          Новое путешествие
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
              <select disabled defaultValue="">
                <option value="">Выбери страну</option>
              </select>
            </label>

            <label>
              Город
              <select disabled defaultValue="">
                <option value="">Выбери город</option>
              </select>
            </label>

          </div>

          <div className="trip-form-note">
            <MapPin size={17} />
            Выбор городов скоро будет доступен
          </div>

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

          <div className="trip-form-actions">

            <button
              type="button"
              className="trip-cancel-button"
              onClick={onClose}
            >
              Отмена
            </button>

            <button
              type="submit"
              className="trip-save-button"
            >
              Создать путешествие
            </button>

          </div>

        </form>
      </section>
    </div>
  )
}

export default TripForm
