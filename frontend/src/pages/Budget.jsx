
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

import {
  Wallet,
  Receipt,
  PiggyBank,
  Luggage,
  ArrowRight,
  RefreshCw
} from 'lucide-react'

import { getTrips } from '../api/trips'
import { getExpenseSummary } from '../api/expenses'

import './Budget.css'

const statuses = {
  wishlist: 'Хочу посетить',
  planned: 'Запланировано',
  visited: 'Посещено'
}

function formatMoney(value, currency) {
  if (value == null) return 'Не задан'

  try {
    return new Intl.NumberFormat('ru-RU', {
      style: 'currency',
      currency
    }).format(Number(value))
  } catch {
    return `${value} ${currency}`
  }
}

// Получение всех личных путешествий

async function loadTrips(token) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const page = await getTrips(token, {
      scope: 'owned',
      limit,
      offset
    })

    items.push(...page.items)
    offset += page.items.length

    if (
      page.items.length === 0 ||
      offset >= page.total
    ) {
      break
    }
  }

  return items
}

function Budget({ token }) {
  const [trips, setTrips] = useState([])
  const [summaries, setSummaries] = useState({})
  const [loading, setLoading] = useState(true)
  const [expensesLoading, setExpensesLoading] = useState(false)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [currencyFilter, setCurrencyFilter] = useState('')

  useEffect(() => {
    let active = true

    setTrips([])
    setSummaries({})
    setError('')

    if (!token) {
      setLoading(false)
      setExpensesLoading(false)
      return
    }

    async function loadData() {
      setLoading(true)
      setExpensesLoading(true)

      try {
        const tripData = await loadTrips(token)

        if (!active) return

        setTrips(tripData)
        setLoading(false)

        const results = {}

        // Загружаем сводки расходов небольшими группами

        for (let i = 0; i < tripData.length; i += 6) {
          if (!active) return

          const batch = tripData.slice(i, i + 6)

          const responses = await Promise.allSettled(
            batch.map(trip =>
              getExpenseSummary(token, trip.id)
            )
          )

          responses.forEach((result, index) => {
            if (result.status === 'fulfilled') {
              results[batch[index].id] = result.value
            }
          })

          if (active) {
            setSummaries({ ...results })
          }
        }

      } catch (err) {
        if (active) {
          setError(
            err.message ||
            'Не удалось загрузить информацию о бюджете'
          )
        }
      } finally {
        if (active) {
          setLoading(false)
          setExpensesLoading(false)
        }
      }
    }

    loadData()

    return () => {
      active = false
    }
  }, [token, reload])

  const currencies = [
    ...new Set(trips.map(trip => trip.currency))
  ]

  const withBudget = trips.filter(
    trip => trip.budget != null
  )

  const withoutBudget = trips.filter(
    trip => trip.budget == null
  )

  const loadedExpensesCount = trips.filter(
    trip => summaries[trip.id] != null
  ).length

  // Итоговые суммы отдельно по каждой валюте

  const totals = currencies.map(currency => {
    const currencyTrips = trips.filter(
      trip => trip.currency === currency
    )

    const budgetTrips = currencyTrips.filter(
      trip => trip.budget != null
    )

    const loadedTrips = currencyTrips.filter(
      trip => summaries[trip.id] != null
    )

    const planned = budgetTrips.reduce(
      (sum, trip) =>
        sum + Math.round(Number(trip.budget) * 100),
      0
    ) / 100

    const spent = loadedTrips.reduce(
      (sum, trip) =>
        sum + Math.round(
          Number(summaries[trip.id].total) * 100
        ),
      0
    ) / 100

    const complete =
      loadedTrips.length === currencyTrips.length

    const remainingComplete =
      budgetTrips.length > 0 &&
      budgetTrips.every(
        trip => summaries[trip.id]?.remaining != null
      )

    const remaining = remainingComplete
      ? budgetTrips.reduce(
          (sum, trip) =>
            sum + Math.round(
              Number(summaries[trip.id].remaining) * 100
            ),
          0
        ) / 100
      : null

    return {
      currency,
      planned,
      spent,
      remaining,
      complete,
      hasBudget: budgetTrips.length > 0,
      loadedCount: loadedTrips.length,
      tripCount: currencyTrips.length
    }
  })

  const filteredTrips = trips.filter(trip =>
    !currencyFilter ||
    trip.currency === currencyFilter
  )

  function refresh() {
    setReload(prev => prev + 1)
  }

  return (
    <div className="budget-page">

      <div className="page-header">
        <div>
          <h1>Бюджет путешествий</h1>
          <p>
            Планируй расходы и контролируй свои финансы
          </p>
        </div>
      </div>

      <div className="budget-banner">

        <div>
          <span>Путешествуй с удовольствием</span>

          <h2>Твои путешествия — твой бюджет</h2>

          <p>
            Следи за расходами и планируй новые приключения.
          </p>
        </div>

        <Wallet size={85} strokeWidth={1} />

      </div>

      {!token ? (
        <div className="budget-empty">

          <Wallet size={48} />

          <h2>Планируй бюджет путешествий</h2>

          <p>
            Войди в аккаунт, чтобы увидеть свои расходы.
          </p>

          <Link to="/login" className="budget-primary">
            Войти в аккаунт
          </Link>

        </div>
      ) : loading ? (
        <div className="budget-empty">
          <Wallet size={45} />
          <p>Загружаем бюджет...</p>
        </div>
      ) : error ? (
        <div className="budget-empty">

          <h2>Не удалось загрузить бюджет</h2>

          <p>{error}</p>

          <button
            className="budget-primary"
            onClick={refresh}
          >
            Повторить
          </button>

        </div>
      ) : trips.length === 0 ? (
        <div className="budget-empty">

          <Luggage size={48} />

          <h2>Пока нет путешествий</h2>

          <p>
            Создай путешествие и запланируй его бюджет.
          </p>

          <Link to="/trips" className="budget-primary">
            Мои путешествия
          </Link>

        </div>
      ) : (
        <>

          {/* Общая статистика */}

          <div className="budget-stats">

            <article className="budget-stat">
              <Luggage size={25} />

              <span>Всего путешествий</span>

              <strong>{trips.length}</strong>
            </article>

            <article className="budget-stat">
              <Wallet size={25} />

              <span>С запланированным бюджетом</span>

              <strong>{withBudget.length}</strong>
            </article>

            <article className="budget-stat">
              <PiggyBank size={25} />

              <span>Без бюджета</span>

              <strong>{withoutBudget.length}</strong>
            </article>

          </div>

          {/* Итоги по валютам */}

          <section className="budget-section">

            <div className="budget-section-heading">

              <h2>Общий бюджет</h2>

              <button
                className="budget-secondary"
                disabled={expensesLoading}
                onClick={refresh}
              >
                <RefreshCw size={17} />
                Обновить
              </button>

            </div>

            {expensesLoading ? (
              <p className="budget-note">
                Загружаем фактические расходы...
              </p>
            ) : loadedExpensesCount < trips.length && (
              <div className="budget-notice">
                <Receipt size={22} />

                <p>
                  Фактические расходы получены для{' '}
                  {loadedExpensesCount} из {trips.length}
                  {' '}путешествий. Недоступные данные
                  не считаются нулевыми расходами.
                </p>
              </div>
            )}

            <div className="budget-currency-list">

              {totals.map(item => (
                <article
                  className="budget-currency-card"
                  key={item.currency}
                >

                  <div className="budget-currency-heading">

                    <h3>{item.currency}</h3>

                    <span>
                      Путешествий: {item.tripCount}
                    </span>

                  </div>

                  <div className="budget-money-grid">

                    <div>
                      <span>Запланировано</span>

                      <strong>
                        {item.hasBudget
                          ? formatMoney(
                              item.planned,
                              item.currency
                            )
                          : 'Не задано'}
                      </strong>
                    </div>

                    <div>
                      <span>
                        {item.complete
                          ? 'Потрачено'
                          : 'Известные расходы'}
                      </span>

                      <strong>
                        {item.loadedCount > 0
                          ? formatMoney(
                              item.spent,
                              item.currency
                            )
                          : 'Нет данных'}
                      </strong>
                    </div>

                    <div>
                      <span>
                        Остаток по поездкам с бюджетом
                      </span>

                      <strong className={
                        item.remaining != null &&
                        item.remaining < 0
                          ? 'budget-negative'
                          : ''
                      }>
                        {item.remaining != null
                          ? formatMoney(
                              item.remaining,
                              item.currency
                            )
                          : 'Нет данных'}
                      </strong>
                    </div>

                  </div>

                  {!item.complete && (
                    <small className="budget-note">
                      Данные расходов: {item.loadedCount}
                      {' из '}
                      {item.tripCount} путешествий
                    </small>
                  )}

                </article>
              ))}

            </div>

          </section>

          {/* Бюджет отдельных путешествий */}

          <section className="budget-section">

            <div className="budget-section-heading">

              <h2>Бюджет по путешествиям</h2>

              <select
                value={currencyFilter}
                onChange={event =>
                  setCurrencyFilter(event.target.value)
                }
                aria-label="Фильтр по валюте"
              >
                <option value="">Все валюты</option>

                {currencies.map(currency => (
                  <option
                    key={currency}
                    value={currency}
                  >
                    {currency}
                  </option>
                ))}

              </select>

            </div>

            <div className="budget-trips-list">

              {filteredTrips.map(trip => {
                const summary = summaries[trip.id]

                const budget = trip.budget == null
                  ? null
                  : Number(trip.budget)

                const spent = summary == null
                  ? null
                  : Number(summary.total)

                const progress =
                  budget > 0 && spent != null
                    ? Math.min(
                        100,
                        Math.max(0, spent / budget * 100)
                      )
                    : 0

                const overBudget =
                  summary?.remaining != null &&
                  Number(summary.remaining) < 0

                return (
                  <article
                    className="budget-trip-card"
                    key={trip.id}
                  >

                    <div className="budget-trip-header">

                      <div>
                        <span className={
                          `budget-status ${trip.status}`
                        }>
                          {statuses[trip.status] || trip.status}
                        </span>

                        <h3>{trip.title}</h3>
                      </div>

                      <Link
                        className="budget-trip-link"
                        to={`/trips/${trip.id}`}
                      >
                        Подробнее
                        <ArrowRight size={17} />
                      </Link>

                    </div>

                    <div className="budget-money-grid">

                      <div>
                        <span>Бюджет</span>

                        <strong>
                          {formatMoney(
                            trip.budget,
                            trip.currency
                          )}
                        </strong>
                      </div>

                      <div>
                        <span>Потрачено</span>

                        <strong>
                          {summary
                            ? formatMoney(
                                summary.total,
                                trip.currency
                              )
                            : 'Нет данных'}
                        </strong>
                      </div>

                      <div>
                        <span>Остаток</span>

                        <strong className={
                          overBudget
                            ? 'budget-negative'
                            : ''
                        }>
                          {summary
                            ? formatMoney(
                                summary.remaining,
                                trip.currency
                              )
                            : 'Нет данных'}
                        </strong>
                      </div>

                    </div>

                    {budget > 0 && summary && (
                      <div className="budget-progress">

                        <div className="budget-progress-label">

                          <span>Использовано бюджета</span>

                          <strong>
                            {Math.round(spent / budget * 100)}%
                          </strong>

                        </div>

                        <div className="budget-progress-track">

                          <div
                            className={
                              overBudget
                                ? 'budget-progress-fill over-budget'
                                : 'budget-progress-fill'
                            }
                            style={{
                              width: `${progress}%`
                            }}
                          />

                        </div>

                      </div>
                    )}

                    {overBudget && (
                      <p className="budget-negative">
                        Бюджет превышен
                      </p>
                    )}

                  </article>
                )
              })}

            </div>

          </section>

        </>
      )}

    </div>
  )
}

export default Budget
