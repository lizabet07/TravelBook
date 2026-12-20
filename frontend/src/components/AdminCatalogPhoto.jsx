import { useEffect, useState } from 'react'

import { API_URL } from '../api/client'
import { deleteAttractionPhoto, saveAttractionPhoto } from '../api/catalog'

const imageTypes = ['image/jpeg', 'image/png', 'image/webp']
const maxBytes = 2 * 1024 * 1024

function photoError(error, fallback) {
  if (error.status === 401) return 'Сессия истекла. Войди снова.'
  if (error.status === 403) return 'Для этого действия нужны права администратора.'
  if (error.status === 404) return 'Достопримечательность больше недоступна.'
  if (error.code === 'photo_dimensions_too_large') return 'Разрешение изображения превышает допустимый предел.'
  if (error.status === 413) return 'Файл превышает лимит 2 МиБ.'
  if (error.status === 415) return 'Файл должен быть действительным изображением JPEG, PNG или WebP.'
  if (error.status === 422) return 'Проверь автора, HTTPS-ссылку на источник и лицензию.'
  return fallback
}

function CurrentPhoto({ photo }) {
  const [failed, setFailed] = useState(false)
  if (!photo) return <p>У достопримечательности нет фотографии.</p>
  const url = `${API_URL.replace(/\/$/, '')}${photo.content_url}`
  return (
    <figure>
      {failed ? <p>Не удалось загрузить фотографию.</p> : (
        <img src={url} alt={photo.title} onError={() => setFailed(true)} />
      )}
      <figcaption>
        <p>Автор: {photo.author}{photo.credit && ` · ${photo.credit}`}</p>
        <div className="admin-actions">
          <a href={url} target="_blank" rel="noopener noreferrer">Открыть файл</a>
          <a href={photo.source_url} target="_blank" rel="noopener noreferrer">Источник</a>
          <a href={photo.license_url} target="_blank" rel="noopener noreferrer">{photo.license_code}</a>
        </div>
      </figcaption>
    </figure>
  )
}

function PhotoForm({ busy, onSave, onCancel }) {
  const [preview, setPreview] = useState('')
  const [ready, setReady] = useState(false)
  const [fileError, setFileError] = useState('')

  useEffect(() => {
    if (preview) return () => URL.revokeObjectURL(preview)
  }, [preview])

  function selectFile(event) {
    const file = event.target.files[0]
    setReady(false)
    setPreview('')
    setFileError('')
    if (!file) return
    if (!imageTypes.includes(file.type) || !file.size || file.size > maxBytes) {
      event.target.value = ''
      setFileError('Выбери изображение JPEG, PNG или WebP размером до 2 МиБ.')
      return
    }
    setPreview(URL.createObjectURL(file))
  }

  function submit(event) {
    event.preventDefault()
    if (ready && !busy) onSave(new FormData(event.currentTarget))
  }

  return (
    <form className="admin-form admin-photo-form" aria-label="Форма фотографии" onSubmit={submit}>
      <fieldset disabled={busy}>
        <div className="admin-fields">
          <label className="admin-full">
            Файл фотографии
            <input name="file" type="file" accept={imageTypes.join(',')} required onChange={selectFile} />
          </label>
          {fileError && <p className="admin-error admin-full" role="alert">{fileError}</p>}
          {preview && (
            <figure className="admin-full">
              <img src={preview} alt="Предварительный просмотр фотографии" onLoad={() => setReady(true)} onError={() => {
                setReady(false)
                setFileError('Не удалось прочитать изображение. Выбери другой файл.')
              }} />
            </figure>
          )}
          <label>
            Автор
            <input name="author" maxLength={1024} required />
          </label>
          <label>
            Лицензия
            <select name="license_code" defaultValue="" required>
              <option value="">Выбери лицензию</option>
              <option>CC BY 4.0</option>
              <option>CC BY-SA 4.0</option>
              <option>CC0 1.0</option>
            </select>
          </label>
          <label className="admin-full">
            HTTPS-ссылка на источник
            <input name="source_url" type="url" maxLength={2048} placeholder="https://…" required />
          </label>
          <label className="admin-full">
            Дополнительное указание авторства
            <input name="credit" maxLength={2048} />
          </label>
        </div>
        <div className="admin-actions">
          <button type="submit" className="primary-button" disabled={!ready}>
            {busy ? 'Сохраняем…' : 'Сохранить фотографию'}
          </button>
          <button type="button" className="admin-secondary" onClick={onCancel}>Отмена</button>
        </div>
      </fieldset>
    </form>
  )
}

export default function AdminCatalogPhoto({ token, attraction, onChange }) {
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const { id, photo } = attraction

  async function save(data) {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const saved = await saveAttractionPhoto(token, id, data)
      onChange(saved)
      setEditing(false)
      setSuccess(photo ? 'Фотография заменена.' : 'Фотография загружена.')
    } catch (err) {
      setError(photoError(err, 'Не удалось сохранить фотографию.'))
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm(`Удалить фотографию «${attraction.name}»? Импорт Commons не восстановит её.`)) return
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await deleteAttractionPhoto(token, id)
      onChange(null)
      setEditing(false)
      setSuccess('Фотография удалена.')
    } catch (err) {
      setError(photoError(err, 'Не удалось удалить фотографию.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="admin-photo" aria-label="Фотография каталога">
      <h3>Фотография каталога</h3>
      <CurrentPhoto key={photo?.content_url ?? 'empty'} photo={photo} />
      <p className="admin-muted">JPEG, PNG или WebP до 2 МиБ. Используй фотографии, которые разрешено публиковать.</p>
      {error && <p className="admin-error" role="alert">{error}</p>}
      {success && <p className="admin-success" role="status">{success}</p>}
      {editing ? <PhotoForm busy={busy} onSave={save} onCancel={() => { setEditing(false); setError('') }} /> : (
        <div className="admin-actions">
          <button type="button" className="admin-secondary" disabled={busy} onClick={() => {
            setEditing(true)
            setError('')
            setSuccess('')
          }}>{photo ? 'Заменить фотографию' : 'Загрузить фотографию'}</button>
          {photo && <button type="button" className="admin-danger" disabled={busy} onClick={remove}>Удалить фотографию</button>}
        </div>
      )}
    </section>
  )
}
