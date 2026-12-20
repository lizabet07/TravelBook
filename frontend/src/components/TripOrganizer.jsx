import { useState, useEffect } from 'react'

import {
  CalendarDays,
  Clock,
  Plus,
  Pencil,
  Trash2,
  Check,
  Luggage,
  MapPin,
  RefreshCw
} from 'lucide-react'

import {
  getPlanItems,
  createPlanItem,
  updatePlanItem,
  deletePlanItem,
  getPackingItems,
  createPackingItem,
  updatePackingItem,
  deletePackingItem
} from '../api/tripOrganizer'

import { getAttractions } from '../api/catalog'

import './TripOrganizer.css'

function formatDate(value) {
  return new Date(`${value}T00:00:00`)
    .toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'long',
      weekday: 'long'
    })
}

function emptyPlan(startDate) {
  const now = new Date()

  const today = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, '0'),
    String(now.getDate()).padStart(2, '0')
  ].join('-')

  return {
    day_date: startDate || today,
    starts_at: '',
    title: '',
    notes: '',
    attraction_id: ''
  }
}

// Общая загрузка данных

function useTripItems(token, tripId, fetchItems) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let active = true

    if (!token || !tripId) return

    fetchItems(token, tripId)
      .then(data => {
        if (active) {
          setItems(data)
          setError('')
        }
      })
      .catch(err => {
        if (active) {
          setError(
            err.status === 404 || err.status === 405
              ? 'Раздел пока недоступен на сервере.'
              : err.message || 'Не удалось загрузить данные'
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, tripId, fetchItems, reload])

  function refresh() {
    setLoading(true)
    setReload(prev => prev + 1)
  }

  return { items, loading, error, refresh }
}

function LoadingState({ loading, error, refresh }) {
  return (
    <div className="organizer-empty">
      {loading ? (
        <p>Загружаем данные...</p>
      ) : (
        <>
          <p>{error}</p>

          <button
            className="organizer-primary"
            onClick={refresh}
          >
            <RefreshCw size={16} />
            Повторить
          </button>
        </>
      )}
    </div>
  )
}

// План по дням

function TripPlan({
  token,
  tripId,
  startDate,
  cityIds,
  canEdit
}) {
  const {
    items,
    loading,
    error,
    refresh
  } = useTripItems(token, tripId, getPlanItems)

  const [form, setForm] = useState(
    () => emptyPlan(startDate)
  )

  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const [attractions, setAttractions] = useState([])
  const [catalogError, setCatalogError] = useState(false)

  useEffect(() => {
    let active = true

    getAttractions()
      .then(data => {
        if (active) {
          setAttractions(data)
          setCatalogError(false)
        }
      })
      .catch(() => {
        if (active) setCatalogError(true)
      })

    return () => {
      active = false
    }
  }, [])

  const tripAttractions = attractions.filter(item =>
    cityIds.some(id =>
      String(id) === String(item.city_id)
    )
  )

  function changeField(event) {
    if (!canEdit) return

    const { name, value } = event.target

    setForm(prev => ({
      ...prev,
      [name]: value
    }))

    setActionError('')
  }

  function openCreate() {
    if (!canEdit) return

    setEditingId(null)
    setForm(emptyPlan(startDate))
    setActionError('')
    setShowForm(true)
  }

  function openEdit(item) {
    if (!canEdit) return

    setEditingId(item.id)

    setForm({
      day_date: item.day_date,
      starts_at: item.starts_at || '',
      title: item.title,
      notes: item.notes || '',
      attraction_id: item.attraction_id == null
        ? ''
        : String(item.attraction_id)
    })

    setActionError('')
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditingId(null)
    setForm(emptyPlan(startDate))
    setActionError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (!canEdit || busy || loading || error) return

    if (!form.title.trim() || !form.day_date) {
      setActionError('Укажи название и дату занятия')
      return
    }

    const time = form.starts_at
      ? form.starts_at.length === 5
        ? `${form.starts_at}:00`
        : form.starts_at
      : null

    const data = {
      day_date: form.day_date,
      starts_at: time,
      title: form.title.trim(),
      notes: form.notes.trim() || null,
      attraction_id: form.attraction_id || null
    }

    setBusy(true)
    setActionError('')

    try {
      if (editingId !== null) {
        await updatePlanItem(
          token, tripId, editingId, data
        )
      } else {
        await createPlanItem(token, tripId, data)
      }

      closeForm()
      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось сохранить занятие'
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete(itemId) {
    if (!canEdit || busy || loading || error) return

    if (!window.confirm('Удалить занятие из плана?')) {
      return
    }

    setBusy(true)
    setActionError('')

    try {
      await deletePlanItem(token, tripId, itemId)

      if (String(editingId) === String(itemId)) {
        closeForm()
      }

      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось удалить занятие'
      )
    } finally {
      setBusy(false)
    }
  }

  const sortedItems = [...items].sort((a, b) =>
    a.day_date.localeCompare(b.day_date) ||
    (a.starts_at || '99:99:99').localeCompare(
      b.starts_at || '99:99:99'
    )
  )

  const days = [
    ...new Set(sortedItems.map(item => item.day_date))
  ]

  return (
    <section className="organizer-section">

      <div className="organizer-header">

        <div className="organizer-heading">
          <CalendarDays size={28} />

          <div>
            <h2>План путешествия</h2>

            <p>
              {canEdit
                ? 'Распланируй каждый день поездки'
                : 'Просмотр плана путешествия'}
            </p>
          </div>
        </div>

        {canEdit && !loading && !error && (
          <button
            className="organizer-primary"
            onClick={openCreate}
            disabled={busy || showForm}
          >
            <Plus size={18} />
            Добавить занятие
          </button>
        )}

      </div>

      {loading || error ? (
        <LoadingState
          loading={loading}
          error={error}
          refresh={refresh}
        />
      ) : (
        <>

          {canEdit && showForm && (
            <form
              className="organizer-form"
              onSubmit={handleSubmit}
            >

              <h3>
                {editingId !== null
                  ? 'Редактировать занятие'
                  : 'Новое занятие'}
              </h3>

              <label>
                Название

                <input
                  name="title"
                  value={form.title}
                  onChange={changeField}
                  placeholder="Например, прогулка по городу"
                  required
                />
              </label>

              <div className="organizer-form-grid">

                <label>
                  Дата

                  <input
                    type="date"
                    name="day_date"
                    value={form.day_date}
                    onChange={changeField}
                    required
                  />
                </label>

                <label>
                  Время

                  <input
                    type="time"
                    name="starts_at"
                    step="1"
                    value={form.starts_at}
                    onChange={changeField}
                  />
                </label>

              </div>

              <label>
                Достопримечательность

                <select
                  name="attraction_id"
                  value={form.attraction_id}
                  onChange={changeField}
                >
                  <option value="">
                    Не выбрана
                  </option>

                  {form.attraction_id &&
                    !tripAttractions.some(item =>
                      String(item.id) === form.attraction_id
                    ) && (
                      <option value={form.attraction_id}>
                        Ранее выбранное место
                      </option>
                    )}

                  {tripAttractions.map(item => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}

                </select>
              </label>

              {catalogError && (
                <p className="organizer-error">
                  Каталог недоступен. Можно сохранить
                  занятие без выбора места.
                </p>
              )}

              <label>
                Заметки

                <textarea
                  name="notes"
                  rows={3}
                  value={form.notes}
                  onChange={changeField}
                  placeholder="Билеты, адрес, важные детали..."
                />
              </label>

              <div className="organizer-form-actions">

                <button
                  type="button"
                  className="organizer-secondary"
                  onClick={closeForm}
                  disabled={busy}
                >
                  Отмена
                </button>

                <button
                  type="submit"
                  className="organizer-primary"
                  disabled={busy}
                >
                  <Check size={18} />

                  {busy
                    ? 'Сохранение...'
                    : 'Сохранить'}
                </button>

              </div>

            </form>
          )}

          {actionError && (
            <p className="organizer-error" role="alert">
              {actionError}
            </p>
          )}

          {sortedItems.length === 0 && (
            <div className="organizer-empty">
              <CalendarDays size={38} />

              <p>
                {canEdit
                  ? 'Добавь первое занятие в план'
                  : 'План путешествия пока пуст'}
              </p>
            </div>
          )}

          {days.map(day => (
            <div
              className="organizer-day"
              key={day}
            >

              <h3>{formatDate(day)}</h3>

              {sortedItems
                .filter(item => item.day_date === day)
                .map(item => {
                  const attraction = attractions.find(place =>
                    String(place.id) ===
                    String(item.attraction_id)
                  )

                  return (
                    <article
                      className="organizer-plan-item"
                      key={item.id}
                    >

                      <div className="organizer-time">
                        <Clock size={17} />

                        {item.starts_at
                          ? item.starts_at.slice(0, 5)
                          : 'Без времени'}
                      </div>

                      <div className="organizer-item-info">

                        <strong>{item.title}</strong>

                        {attraction && (
                          <span>
                            <MapPin size={14} />
                            {attraction.name}
                          </span>
                        )}

                        {item.notes && (
                          <p>{item.notes}</p>
                        )}

                      </div>

                      {canEdit && (
                        <div className="organizer-actions">

                          <button
                            className="organizer-icon-button"
                            onClick={() => openEdit(item)}
                            disabled={busy}
                            aria-label="Редактировать занятие"
                          >
                            <Pencil size={17} />
                          </button>

                          <button
                            className="organizer-icon-button organizer-delete"
                            onClick={() => handleDelete(item.id)}
                            disabled={busy}
                            aria-label="Удалить занятие"
                          >
                            <Trash2 size={17} />
                          </button>

                        </div>
                      )}

                    </article>
                  )
                })}

            </div>
          ))}

        </>
      )}

    </section>
  )
}

// Список вещей

function TripPacking({ token, tripId, canEdit }) {
  const {
    items,
    loading,
    error,
    refresh
  } = useTripItems(token, tripId, getPackingItems)

  const [name, setName] = useState('')
  const [editingId, setEditingId] = useState(null)
  const [filter, setFilter] = useState('all')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const readyCount = items.filter(
    item => item.is_ready
  ).length

  const percentage = items.length
    ? Math.round(readyCount / items.length * 100)
    : 0

  const filteredItems = items.filter(item => {
    if (filter === 'ready') return item.is_ready
    if (filter === 'pending') return !item.is_ready
    return true
  })

  function cancelEdit() {
    setEditingId(null)
    setName('')
    setActionError('')
  }

  function openEdit(item) {
    if (!canEdit) return

    setEditingId(item.id)
    setName(item.name)
    setActionError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (
      !canEdit ||
      busy ||
      loading ||
      error ||
      !name.trim()
    ) {
      return
    }

    setBusy(true)
    setActionError('')

    try {
      if (editingId !== null) {
        await updatePackingItem(
          token,
          tripId,
          editingId,
          { name: name.trim() }
        )
      } else {
        await createPackingItem(token, tripId, {
          name: name.trim(),
          is_ready: false
        })
      }

      cancelEdit()
      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось сохранить вещь'
      )
    } finally {
      setBusy(false)
    }
  }

  async function toggleItem(item) {
    if (!canEdit || busy || loading || error) return

    setBusy(true)
    setActionError('')

    try {
      await updatePackingItem(
        token,
        tripId,
        item.id,
        { is_ready: !item.is_ready }
      )

      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось изменить готовность'
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete(itemId) {
    if (!canEdit || busy || loading || error) return

    if (!window.confirm('Удалить вещь из списка?')) {
      return
    }

    setBusy(true)
    setActionError('')

    try {
      await deletePackingItem(token, tripId, itemId)

      if (String(editingId) === String(itemId)) {
        cancelEdit()
      }

      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось удалить вещь'
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="organizer-section">

      <div className="organizer-header">

        <div className="organizer-heading">
          <Luggage size={28} />

          <div>
            <h2>Список вещей</h2>

            <p>
              {canEdit
                ? 'Не забудь ничего важного'
                : 'Просмотр списка вещей'}
            </p>
          </div>
        </div>

      </div>

      {loading || error ? (
        <LoadingState
          loading={loading}
          error={error}
          refresh={refresh}
        />
      ) : (
        <>

          <div className="packing-progress">

            <div className="packing-progress-heading">
              <span>
                Собрано {readyCount} из {items.length}
              </span>

              <strong>{percentage}%</strong>
            </div>

            <div className="packing-progress-track">

              <div
                className="packing-progress-fill"
                style={{ width: `${percentage}%` }}
              />

            </div>

            {items.length > 0 &&
              readyCount === items.length && (
                <p>Все вещи собраны!</p>
              )}

          </div>

          {canEdit && (
            <form
              className="packing-form"
              onSubmit={handleSubmit}
            >

              <input
                value={name}
                onChange={event => {
                  setName(event.target.value)
                  setActionError('')
                }}
                placeholder="Например, паспорт"
                aria-label="Название вещи"
                required
              />

              <button
                type="submit"
                className="organizer-primary"
                disabled={busy || !name.trim()}
              >
                {editingId !== null
                  ? <Check size={18} />
                  : <Plus size={18} />}

                {editingId !== null
                  ? 'Сохранить'
                  : 'Добавить'}
              </button>

              {editingId !== null && (
                <button
                  type="button"
                  className="organizer-secondary"
                  disabled={busy}
                  onClick={cancelEdit}
                >
                  Отмена
                </button>
              )}

            </form>
          )}

          {actionError && (
            <p className="organizer-error" role="alert">
              {actionError}
            </p>
          )}

          <div className="packing-filters">

            {[
              ['all', 'Все'],
              ['pending', 'Не собраны'],
              ['ready', 'Собраны']
            ].map(([value, label]) => (
              <button
                type="button"
                key={value}
                className={
                  filter === value ? 'active' : ''
                }
                onClick={() => setFilter(value)}
              >
                {label}
              </button>
            ))}

          </div>

          {filteredItems.length === 0 ? (
            <div className="organizer-empty">

              <Luggage size={38} />

              <p>
                {items.length === 0
                  ? canEdit
                    ? 'Добавь первую вещь в список'
                    : 'Список вещей пока пуст'
                  : 'В этой категории пока нет вещей'}
              </p>

            </div>
          ) : (
            <div className="packing-list">

              {filteredItems.map(item => (
                <article
                  className={`packing-item ${
                    item.is_ready ? 'is-ready' : ''
                  }`}
                  key={item.id}
                >

                  <label className="packing-item-label">

                    <input
                      type="checkbox"
                      checked={item.is_ready}
                      onChange={() => toggleItem(item)}
                      disabled={!canEdit || busy}
                    />

                    <span>{item.name}</span>

                  </label>

                  {canEdit && (
                    <div className="organizer-actions">

                      <button
                        className="organizer-icon-button"
                        onClick={() => openEdit(item)}
                        disabled={busy}
                        aria-label="Редактировать вещь"
                      >
                        <Pencil size={17} />
                      </button>

                      <button
                        className="organizer-icon-button organizer-delete"
                        onClick={() => handleDelete(item.id)}
                        disabled={busy}
                        aria-label="Удалить вещь"
                      >
                        <Trash2 size={17} />
                      </button>

                    </div>
                  )}

                </article>
              ))}

            </div>
          )}

        </>
      )}

    </section>
  )
}

// Главный компонент

function TripOrganizer({
  token,
  tripId,
  startDate,
  cityIds = [],
  canEdit = false
}) {
  if (!token || !tripId) return null

  return (
    <>
      <TripPlan
        token={token}
        tripId={tripId}
        startDate={startDate}
        cityIds={cityIds}
        canEdit={canEdit}
      />

      <TripPacking
        token={token}
        tripId={tripId}
        canEdit={canEdit}
      />
    </>
  )
}

export default TripOrganizer