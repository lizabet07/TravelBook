import { useEffect, useState } from 'react'
import { Plus, Search, Shield } from 'lucide-react'

import { deleteAttraction, getAttractionPage, getCities, getCountries, saveAttraction } from '../api/catalog'
import AttractionReviews from '../components/AttractionReviews'
import AdminCatalogPhoto from '../components/AdminCatalogPhoto'
import './AdminPanel.css'

const pageSize = 12
const emptyFilters = { q: '', country_id: '', city_id: '' }

function errorMessage(error, fallback) {
  if (error.status === 401) return 'Сессия истекла. Войди снова.'
  if (error.status === 403) return 'Для этого действия нужны права администратора.'
  if (error.status === 404) return 'Запись больше недоступна. Обнови каталог.'
  if (error.status === 409) return 'Операцию нельзя выполнить из-за связанных данных.'
  if (error.code === 'invalid_attraction_city') return 'Выбранный город больше недоступен.'
  if (error.status === 422) return 'Проверь название, адрес и выбранный город.'
  return fallback
}

function AttractionForm({ item, cities, defaultCity, busy, onSave, onCancel }) {
  const [values, setValues] = useState({
    name: item?.name ?? '',
    city_id: item?.city_id ?? defaultCity,
    address: item?.address ?? '',
    description: item?.description ?? ''
  })

  function change({ target }) {
    setValues(previous => ({ ...previous, [target.name]: target.value }))
  }

  function submit(event) {
    event.preventDefault()
    const data = {
      name: values.name.trim(),
      address: values.address.trim() || null,
      description: values.description.trim() || null
    }
    if (!item) data.city_id = values.city_id
    onSave(item?.id, data)
  }

  return (
    <form className="admin-surface admin-form" onSubmit={submit} aria-labelledby="admin-form-title">
      <h2 id="admin-form-title">{item ? 'Редактирование достопримечательности' : 'Новая достопримечательность'}</h2>
      <fieldset disabled={busy}>
        <div className="admin-fields">
          <label>
            Название
            <input name="name" value={values.name} onChange={change} maxLength={160} required autoFocus />
          </label>
          <label>
            Город достопримечательности
            <select name="city_id" value={values.city_id} onChange={change} required disabled={Boolean(item)}>
              <option value="">Выбери город</option>
              {cities.map(city => <option key={city.id} value={city.id}>{city.label}</option>)}
            </select>
          </label>
          <label className="admin-full">
            Адрес
            <input name="address" value={values.address} onChange={change} maxLength={240} />
          </label>
          <label className="admin-full">
            Описание
            <textarea name="description" rows={4} value={values.description} onChange={change} />
          </label>
        </div>
        <div className="admin-actions">
          <button type="submit" className="primary-button" disabled={!values.name.trim()}>
            {busy ? 'Сохраняем…' : 'Сохранить'}
          </button>
          <button type="button" className="admin-secondary" onClick={onCancel}>Отмена</button>
        </div>
      </fieldset>
    </form>
  )
}

export default function AdminPanel({ token, profile }) {
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])
  const [referenceError, setReferenceError] = useState('')
  const [referenceReady, setReferenceReady] = useState(false)
  const [filters, setFilters] = useState(emptyFilters)
  const [query, setQuery] = useState({ ...emptyFilters, cursors: [null] })
  const [page, setPage] = useState(null)
  const [listError, setListError] = useState('')
  const [editor, setEditor] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([getCountries(), getCities()]).then(([countries, cities]) => {
      if (!active) return
      setCountries(countries)
      setCities(cities)
      setReferenceReady(true)
    }).catch(() => {
      if (active) setReferenceError('Не удалось загрузить страны и города.')
    })
    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true
    const params = { cursor: query.cursors.at(-1), limit: pageSize }
    for (const key of Object.keys(emptyFilters)) {
      if (query[key]) params[key] = query[key]
    }
    getAttractionPage(params).then(result => {
      if (active) setPage(result)
    }).catch(err => {
      if (active) setListError(errorMessage(err, 'Не удалось загрузить каталог.'))
    })
    return () => { active = false }
  }, [query])

  const countryNames = new Map(countries.map(country => [country.id, country.name]))
  const cityOptions = cities.map(city => ({
    ...city, label: `${city.name}, ${countryNames.get(city.country_id) ?? 'страна загружается'}`
  }))
  const filteredCities = cityOptions.filter(city => !filters.country_id || city.country_id === filters.country_id)

  function load(nextQuery) {
    setPage(null)
    setListError('')
    setQuery({ ...nextQuery })
  }

  function openEditor(item) {
    setError('')
    setSuccess('')
    setEditor({ item })
  }

  async function save(id, data) {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await saveAttraction(token, id, data)
      setEditor(null)
      setSuccess(id ? 'Изменения сохранены.' : 'Достопримечательность добавлена.')
      load(query)
    } catch (err) {
      setError(errorMessage(err, 'Не удалось сохранить достопримечательность.'))
    } finally {
      setBusy(false)
    }
  }

  async function remove(item) {
    if (!window.confirm(`Удалить «${item.name}» из каталога? Действие необратимо.`)) return
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await deleteAttraction(token, item.id)
      if (selectedId === item.id) setSelectedId(null)
      if (editor?.item?.id === item.id) setEditor(null)
      setSuccess('Достопримечательность удалена.')
      const cursors = page.items.length === 1 && query.cursors.length > 1
        ? query.cursors.slice(0, -1) : query.cursors
      load({ ...query, cursors })
    } catch (err) {
      setError(errorMessage(err, 'Не удалось удалить достопримечательность.'))
    } finally {
      setBusy(false)
    }
  }

  function refreshAfterModeration() {
    setSuccess('Отзыв удалён.')
    load(query)
  }

  function updatePhoto(id, photo) {
    setPage(previous => previous && ({
      ...previous,
      items: previous.items.map(item => item.id === id ? { ...item, photo } : item)
    }))
  }

  return (
    <div className="admin-panel">
      <header className="page-header">
        <div>
          <h1><Shield aria-hidden="true" /> Администрирование</h1>
          <p>Каталог достопримечательностей и модерация отзывов</p>
        </div>
        <button type="button" className="primary-button" disabled={busy || !referenceReady} onClick={() => openEditor(null)}>
          <Plus aria-hidden="true" size={18} /> Добавить достопримечательность
        </button>
      </header>

      {referenceError && <p className="admin-error" role="alert">{referenceError}</p>}
      {error && <p className="admin-error" role="alert">{error}</p>}
      {success && <p className="admin-success" role="status">{success}</p>}

      {editor && (
        <AttractionForm
          key={editor.item?.id ?? 'new'}
          item={editor.item}
          cities={cityOptions}
          defaultCity={filters.city_id}
          busy={busy}
          onSave={save}
          onCancel={() => { setEditor(null); setError('') }}
        />
      )}

      <form className="admin-surface admin-filters" aria-label="Фильтры каталога" onSubmit={event => {
        event.preventDefault()
        load({ ...filters, q: filters.q.trim(), cursors: [null] })
      }}>
        <label>
          Поиск по названию
          <input type="search" maxLength={120} value={filters.q} onChange={event => setFilters({ ...filters, q: event.target.value })} />
        </label>
        <label>
          Страна
          <select value={filters.country_id} disabled={!referenceReady} onChange={event => setFilters({ ...filters, country_id: event.target.value, city_id: '' })}>
            <option value="">Все страны</option>
            {countries.map(country => <option key={country.id} value={country.id}>{country.name}</option>)}
          </select>
        </label>
        <label>
          Город
          <select value={filters.city_id} disabled={!referenceReady} onChange={event => setFilters({ ...filters, city_id: event.target.value })}>
            <option value="">Все города</option>
            {filteredCities.map(city => <option key={city.id} value={city.id}>{city.label}</option>)}
          </select>
        </label>
        <button type="submit" className="primary-button" disabled={busy}><Search aria-hidden="true" size={16} /> Найти</button>
      </form>

      {listError ? (
        <div className="admin-surface">
          <p role="alert">{listError}</p>
          <button type="button" className="admin-secondary" onClick={() => load(query)}>Повторить</button>
        </div>
      ) : !page ? <p role="status">Загружаем каталог…</p> : (
        <section className="admin-list" aria-label="Достопримечательности">
          {page.items.length === 0 && <p>По заданным условиям ничего не найдено.</p>}
          {page.items.map(item => (
            <article key={item.id} className="admin-surface admin-entry">
              <div>
                <h2>{item.name}</h2>
                <p>{cityOptions.find(city => city.id === item.city_id)?.label ?? item.city_id}</p>
                {item.address && <p>{item.address}</p>}
                <p className="admin-muted">{item.photo ? 'Фото есть' : 'Без фото'} · Отзывы: {item.review_count}</p>
              </div>
              <div className="admin-actions">
                <button type="button" className="admin-secondary" disabled={busy || !referenceReady} onClick={() => openEditor(item)}>Редактировать</button>
                <button type="button" className="admin-secondary" disabled={busy} onClick={() => setSelectedId(selectedId === item.id ? null : item.id)}>
                  {selectedId === item.id ? 'Скрыть фото и отзывы' : 'Фото и отзывы'}
                </button>
                <button type="button" className="admin-danger" disabled={busy} onClick={() => remove(item)}>Удалить</button>
              </div>
              {selectedId === item.id && (
                <div className="admin-detail">
                  <AdminCatalogPhoto token={token} attraction={item} onChange={photo => updatePhoto(item.id, photo)} />
                  <AttractionReviews token={token} profile={profile} attractionId={item.id} onChanged={refreshAfterModeration} moderationOnly />
                </div>
              )}
            </article>
          ))}
          {(query.cursors.length > 1 || page.next_cursor != null) && (
            <nav className="admin-actions" aria-label="Страницы каталога">
              <button type="button" className="admin-secondary" disabled={busy || query.cursors.length === 1} onClick={() => load({ ...query, cursors: query.cursors.slice(0, -1) })}>Назад</button>
              <span>Страница {query.cursors.length}</span>
              <button type="button" className="admin-secondary" disabled={busy || page.next_cursor == null} onClick={() => load({ ...query, cursors: [...query.cursors, page.next_cursor] })}>Дальше</button>
            </nav>
          )}
        </section>
      )}
    </div>
  )
}
