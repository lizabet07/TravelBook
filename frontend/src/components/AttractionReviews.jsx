
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import {
  Star,
  MessageSquare,
  Pencil,
  Trash2,
  UserRound,
  RefreshCw
} from 'lucide-react'

import {
  getReviews,
  createReview,
  updateReview,
  deleteReview
} from '../api/reviews'

import './AttractionReviews.css'

function Stars({ rating, onChange, disabled = false }) {
  return (
    <div className="review-stars">
      {[1, 2, 3, 4, 5].map(value =>
        onChange ? (
          <button
            type="button"
            key={value}
            disabled={disabled}
            aria-label={`Оценка ${value} из 5`}
            aria-pressed={rating === value}
            onClick={() => onChange(value)}
          >
            <Star
              size={28}
              fill={value <= rating ? '#dfb66f' : 'none'}
              color={value <= rating ? '#dfb66f' : '#cdd5c9'}
            />
          </button>
        ) : (
          <Star
            key={value}
            size={18}
            fill={value <= rating ? '#dfb66f' : 'none'}
            color={value <= rating ? '#dfb66f' : '#cdd5c9'}
          />
        )
      )}
    </div>
  )
}

function AttractionReviews({
  token,
  profile,
  attractionId,
  onChanged,
  moderationOnly = false
}) {
  const [reviews, setReviews] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [reload, setReload] = useState(0)

  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [editingId, setEditingId] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true

    getReviews(attractionId)
      .then(data => {
        if (active) {
          setReviews(data)
          setError('')
        }
      })
      .catch(err => {
        if (active) {
          setError(
            err.status === 404 || err.status === 405
              ? 'Отзывы пока недоступны на сервере.'
              : err.message || 'Не удалось загрузить отзывы'
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [attractionId, reload])

  const myReview = reviews.find(review =>
    profile?.id != null &&
    String(review.author.id) === String(profile.id)
  )

  const average = reviews.length
    ? reviews.reduce(
        (sum, review) => sum + Number(review.rating),
        0
      ) / reviews.length
    : 0

  function refresh() {
    setLoading(true)
    setReload(prev => prev + 1)
  }

  function openCreate() {
    setRating(0)
    setComment('')
    setEditingId(null)
    setActionError('')
    setShowForm(true)
  }

  function openEdit(review) {
    setRating(review.rating)
    setComment(review.comment || '')
    setEditingId(review.id)
    setActionError('')
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setRating(0)
    setComment('')
    setEditingId(null)
    setActionError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (!token || busy || loading || error) return

    if (rating < 1 || rating > 5) {
      setActionError('Поставь оценку от 1 до 5 звёзд')
      return
    }

    setBusy(true)
    setActionError('')

    const data = {
      rating,
      comment: comment.trim() || null
    }

    try {
      if (editingId !== null) {
        await updateReview(token, editingId, data)
      } else {
        await createReview(token, attractionId, data)
      }

      closeForm()
      refresh()
      onChanged?.(attractionId)

    } catch (err) {
      setActionError(
        err.status === 409
          ? 'Ты уже оставила отзыв на это место.'
          : err.message || 'Не удалось сохранить отзыв'
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete(reviewId) {
    if (!token || busy || loading || error) return

    if (!window.confirm('Удалить этот отзыв?')) return

    setBusy(true)
    setActionError('')

    try {
      await deleteReview(token, reviewId)

      if (String(editingId) === String(reviewId)) {
        closeForm()
      }

      refresh()
      onChanged?.(attractionId)

    } catch (err) {
      setActionError(
        err.message || 'Не удалось удалить отзыв'
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="attraction-reviews">

      <div className="reviews-header">

        <MessageSquare size={25} />

        <h3>Отзывы путешественников</h3>

      </div>

      {loading ? (
        <div className="reviews-empty">
          <p>Загружаем отзывы...</p>
        </div>
      ) : error ? (
        <div className="reviews-empty">

          <MessageSquare size={35} />

          <p>{error}</p>

          <button
            className="reviews-primary"
            onClick={refresh}
          >
            <RefreshCw size={16} />
            Повторить
          </button>

        </div>
      ) : (
        <>

          <div className="reviews-summary">

            <div className="reviews-average">

              <strong>
                {reviews.length ? average.toFixed(1) : '—'}
              </strong>

              <Stars rating={Math.round(average)} />

              <span>
                Всего отзывов: {reviews.length}
              </span>

            </div>

            {!moderationOnly && token && profile && !myReview && !showForm && (
              <button
                className="reviews-primary"
                onClick={openCreate}
                disabled={busy}
              >
                <Pencil size={17} />
                Оставить отзыв
              </button>
            )}

          </div>

          {/* Форма отзыва */}

          {showForm && token && (
            <form
              className="review-form"
              onSubmit={handleSubmit}
            >

              <h4>
                {editingId !== null
                  ? 'Редактировать отзыв'
                  : 'Поделись впечатлениями'}
              </h4>

              <span>Твоя оценка</span>

              <Stars
                rating={rating}
                onChange={setRating}
                disabled={busy}
              />

              <textarea
                value={comment}
                onChange={event =>
                  setComment(event.target.value)
                }
                placeholder="Что тебе понравилось в этом месте?"
                rows={4}
                aria-label="Текст отзыва"
                disabled={busy}
              />

              <div className="review-form-actions">

                <button
                  type="button"
                  className="reviews-secondary"
                  onClick={closeForm}
                  disabled={busy}
                >
                  Отмена
                </button>

                <button
                  type="submit"
                  className="reviews-primary"
                  disabled={busy}
                >
                  {busy ? 'Сохраняем...' : 'Сохранить'}
                </button>

              </div>

            </form>
          )}

          {actionError && (
            <p className="reviews-error" role="alert">
              {actionError}
            </p>
          )}

          {!token && (
            <div className="reviews-login-note">
              <Link to="/login">
                Войди в аккаунт
              </Link>
              , чтобы оставить отзыв.
            </div>
          )}

          {/* Список отзывов */}

          {reviews.length === 0 ? (
            <div className="reviews-empty">

              <MessageSquare size={36} />

              <p>
                Пока никто не оставил отзыв.
                Стань первым путешественником!
              </p>

            </div>
          ) : (
            <div className="reviews-list">

              {reviews.map(review => {

                const isOwner =
                  Boolean(token) &&
                  profile?.id != null &&
                  String(profile.id) ===
                    String(review.author.id)

                const canDelete =
                  isOwner ||
                  (Boolean(token) && profile?.role === 'admin')

                return (
                  <article
                    className="review-card"
                    key={review.id}
                  >

                    <div className="review-card-header">

                      <div className="review-avatar">
                        <UserRound size={23} />
                      </div>

                      <div className="review-author">

                        <strong>
                          {review.author.display_name}
                        </strong>

                        <span>
                          {new Date(review.created_at)
                            .toLocaleDateString('ru-RU')}
                        </span>

                      </div>

                      {isOwner && (
                        <span className="review-own-label">
                          Твой отзыв
                        </span>
                      )}

                    </div>

                    <Stars rating={review.rating} />

                    {review.comment && (
                      <p className="review-comment">
                        {review.comment}
                      </p>
                    )}

                    {((isOwner && !moderationOnly) || canDelete) && (
                      <div className="review-actions">

                        {isOwner && !moderationOnly && (
                          <button
                            onClick={() => openEdit(review)}
                            disabled={busy}
                          >
                            <Pencil size={15} />
                            Редактировать
                          </button>
                        )}

                        {canDelete && (
                          <button
                            className="review-delete"
                            onClick={() => handleDelete(review.id)}
                            disabled={busy}
                          >
                            <Trash2 size={15} />
                            Удалить
                          </button>
                        )}

                      </div>
                    )}

                  </article>
                )
              })}

            </div>
          )}

        </>
      )}

    </section>
  )
}

export default AttractionReviews
