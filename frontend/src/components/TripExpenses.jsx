import { useState, useEffect } from 'react'

import {
  Wallet,
  Plus,
  Pencil,
  Trash2,
  X,
  Receipt,
  RefreshCw
} from 'lucide-react'

import {
  getExpenseCategories,
  getExpenses,
  createExpense,
  updateExpense,
  deleteExpense,
  getExpenseSummary
} from '../api/expenses'

import './TripExpenses.css'

function today() {
  const date = new Date()

  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

function emptyForm() {
  return {
    category_id: '',
    amount: '',
    spent_on: today(),
    description: ''
  }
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

function formatDate(value) {
  return value
    ? new Date(`${value}T00:00:00`)
        .toLocaleDateString('ru-RU')
    : 'Не указана'
}

function TripExpenses({
  token,
  tripId,
  canEdit = false
}) {
  const [categories, setCategories] = useState([])
  const [expenses, setExpenses] = useState([])
  const [summary, setSummary] = useState(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reload, setReload] = useState(0)

  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [categoryFilter, setCategoryFilter] = useState('')

  // Загрузка данных

  useEffect(() => {
    if (!token || !tripId) return

    let active = true

    setLoading(true)
    setError('')

    Promise.all([
      getExpenseCategories(token),
      getExpenses(token, tripId),
      getExpenseSummary(token, tripId)
    ])
      .then(([categoryData, expenseData, summaryData]) => {
        if (!active) return

        setCategories(categoryData)
        setExpenses(expenseData)
        setSummary(summaryData)
      })
      .catch(err => {
        if (!active) return

        setError(
          err.status === 404 || err.status === 405
            ? 'Раздел расходов пока недоступен на сервере.'
            : err.message || 'Не удалось загрузить расходы'
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, tripId, reload])

  function refresh() {
    setLoading(true)
    setReload(prev => prev + 1)
  }

  function getCategoryName(id) {
    return categories.find(
      category => String(category.id) === String(id)
    )?.name || 'Без категории'
  }

  function changeField(event) {
    if (!canEdit) return

    const { name, value } = event.target

    setForm(prev => ({
      ...prev,
      [name]: value
    }))

    setActionError('')
  }

  // Открытие формы добавления

  function openCreate() {
    if (!canEdit) return

    setEditingId(null)
    setForm(emptyForm())
    setActionError('')
    setShowForm(true)
  }

  // Открытие формы редактирования

  function openEdit(expense) {
    if (!canEdit) return

    setEditingId(expense.id)

    setForm({
      category_id: String(expense.category_id),
      amount: String(expense.amount),
      spent_on: expense.spent_on,
      description: expense.description || ''
    })

    setActionError('')
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditingId(null)
    setForm(emptyForm())
    setActionError('')
  }

  // Сохранение расхода

  async function handleSubmit(event) {
    event.preventDefault()

    if (!canEdit || busy || loading || error) return

    setActionError('')

    if (!form.category_id) {
      setActionError('Выбери категорию расхода')
      return
    }

    const amount = form.amount.trim().replace(',', '.')

    if (
      !/^\d{1,10}(\.\d{1,2})?$/.test(amount) ||
      Number(amount) <= 0
    ) {
      setActionError('Укажи корректную сумму больше нуля')
      return
    }

    if (!form.spent_on) {
      setActionError('Укажи дату расхода')
      return
    }

    const [whole, fraction = ''] = amount.split('.')

    const data = {
      category_id: String(form.category_id),
      amount: `${whole}.${fraction.padEnd(2, '0')}`,
      spent_on: form.spent_on,
      description: form.description.trim() || null
    }

    setBusy(true)

    try {
      if (editingId !== null) {
        await updateExpense(
          token,
          tripId,
          editingId,
          data
        )
      } else {
        await createExpense(token, tripId, data)
      }

      closeForm()
      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось сохранить расход'
      )
    } finally {
      setBusy(false)
    }
  }

  // Удаление расхода

  async function handleDelete(expenseId) {
    if (!canEdit || busy || loading || error) return

    if (!window.confirm('Удалить этот расход?')) {
      return
    }

    setBusy(true)
    setActionError('')

    try {
      await deleteExpense(
        token,
        tripId,
        expenseId
      )

      if (String(editingId) === String(expenseId)) {
        closeForm()
      }

      refresh()
    } catch (err) {
      setActionError(
        err.message || 'Не удалось удалить расход'
      )
    } finally {
      setBusy(false)
    }
  }

  const currency = summary?.currency

  const filteredExpenses = expenses
    .filter(expense =>
      !categoryFilter ||
      String(expense.category_id) === categoryFilter
    )
    .sort((a, b) =>
      b.spent_on.localeCompare(a.spent_on)
    )

  const budget = summary?.budget == null
    ? null
    : Number(summary.budget)

  const total = Number(summary?.total || 0)

  const progress = budget > 0
    ? Math.min(100, Math.max(0, total / budget * 100))
    : 0

  const overBudget =
    summary?.remaining != null &&
    Number(summary.remaining) < 0

  if (!token || !tripId) return null

  return (
    <section className="trip-expenses">

      <div className="expenses-header">

        <div className="expenses-heading">
          <Wallet size={28} />

          <div>
            <h2>Расходы путешествия</h2>

            <p>
              {canEdit
                ? 'Контролируй свой бюджет'
                : 'Просмотр расходов путешествия'}
            </p>
          </div>
        </div>

        {canEdit && !loading && !error && summary && (
          <button
            className="expenses-primary"
            onClick={openCreate}
            disabled={
              busy ||
              showForm ||
              categories.length === 0
            }
          >
            <Plus size={19} />
            Добавить расход
          </button>
        )}

      </div>

      {loading ? (
        <div className="expenses-empty">
          <Receipt size={38} />
          <p>Загружаем расходы...</p>
        </div>
      ) : error ? (
        <div className="expenses-empty">

          <Wallet size={40} />

          <h3>Расходы недоступны</h3>

          <p>{error}</p>

          <button
            className="expenses-primary"
            onClick={refresh}
          >
            <RefreshCw size={17} />
            Повторить
          </button>

        </div>
      ) : summary && (
        <>

          {/* Сводка бюджета */}

          <div className="expenses-stats">

            <div className="expenses-stat">
              <span>Бюджет</span>
              <strong>
                {formatMoney(summary.budget, currency)}
              </strong>
            </div>

            <div className="expenses-stat">
              <span>Потрачено</span>
              <strong>
                {formatMoney(summary.total, currency)}
              </strong>
            </div>

            <div className="expenses-stat">
              <span>Остаток бюджета</span>

              <strong className={
                overBudget ? 'expense-negative' : ''
              }>
                {formatMoney(summary.remaining, currency)}
              </strong>
            </div>

          </div>

          {budget !== null && budget > 0 && (
            <div className="expenses-budget-progress">

              <div className="expenses-progress-label">
                <span>Использовано бюджета</span>

                <strong>
                  {Math.round(total / budget * 100)}%
                </strong>
              </div>

              <div className="expenses-progress-track">
                <div
                  className={overBudget
                    ? 'expenses-progress-fill over-budget'
                    : 'expenses-progress-fill'}
                  style={{ width: `${progress}%` }}
                />
              </div>

            </div>
          )}

          {overBudget && (
            <p className="expenses-warning">
              Бюджет путешествия превышен.
            </p>
          )}

          {/* Форма расхода */}

          {canEdit && showForm && (
            <form
              className="expense-form"
              onSubmit={handleSubmit}
            >

              <div className="expense-form-heading">

                <h3>
                  {editingId !== null
                    ? 'Редактирование расхода'
                    : 'Новый расход'}
                </h3>

                <button
                  type="button"
                  className="expense-icon-button"
                  onClick={closeForm}
                  disabled={busy}
                  aria-label="Закрыть форму"
                >
                  <X size={21} />
                </button>

              </div>

              <div className="expense-form-grid">

                <label>
                  Категория

                  <select
                    name="category_id"
                    value={form.category_id}
                    onChange={changeField}
                    required
                  >
                    <option value="">
                      Выбери категорию
                    </option>

                    {categories.map(category => (
                      <option
                        key={category.id}
                        value={category.id}
                      >
                        {category.name}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  Сумма ({currency})

                  <input
                    type="number"
                    name="amount"
                    min="0.01"
                    max="9999999999.99"
                    step="0.01"
                    placeholder="1500"
                    value={form.amount}
                    onChange={changeField}
                    required
                  />
                </label>

                <label>
                  Дата расхода

                  <input
                    type="date"
                    name="spent_on"
                    value={form.spent_on}
                    onChange={changeField}
                    required
                  />
                </label>

              </div>

              <label>
                Описание

                <textarea
                  name="description"
                  rows={3}
                  placeholder="Например, билеты на самолёт"
                  value={form.description}
                  onChange={changeField}
                />
              </label>

              <div className="expense-form-actions">

                <button
                  type="button"
                  className="expenses-secondary"
                  onClick={closeForm}
                  disabled={busy}
                >
                  Отмена
                </button>

                <button
                  type="submit"
                  className="expenses-primary"
                  disabled={busy}
                >
                  {busy ? 'Сохраняем...' : 'Сохранить'}
                </button>

              </div>

            </form>
          )}

          {actionError && (
            <p className="expenses-warning" role="alert">
              {actionError}
            </p>
          )}

          {/* Расходы по категориям */}

          <div className="expenses-categories">

            <h3>Расходы по категориям</h3>

            {summary.by_category.length === 0 ? (
              <p>Пока нет расходов по категориям.</p>
            ) : (
              summary.by_category.map(category => {

                const percentage = total > 0
                  ? Math.min(
                      100,
                      Math.max(
                        0,
                        Number(category.total) / total * 100
                      )
                    )
                  : 0

                return (
                  <div
                    className="expense-category"
                    key={category.category_id}
                  >

                    <div className="expense-category-label">

                      <span>{category.name}</span>

                      <strong>
                        {formatMoney(category.total, currency)}
                      </strong>

                    </div>

                    <div className="expenses-progress-track">

                      <div
                        className="expenses-progress-fill"
                        style={{
                          width: `${percentage}%`
                        }}
                      />

                    </div>

                  </div>
                )
              })
            )}

          </div>

          {/* История расходов */}

          <div className="expenses-list-heading">

            <h3>История расходов</h3>

            <select
              aria-label="Фильтр по категории"
              value={categoryFilter}
              onChange={event =>
                setCategoryFilter(event.target.value)
              }
            >

              <option value="">Все категории</option>

              {categories.map(category => (
                <option
                  key={category.id}
                  value={category.id}
                >
                  {category.name}
                </option>
              ))}

            </select>

          </div>

          {filteredExpenses.length === 0 ? (
            <div className="expenses-empty">
              <Receipt size={36} />

              <p>
                {categoryFilter
                  ? 'Нет расходов в этой категории'
                  : canEdit
                    ? 'Ты пока не добавила ни одного расхода'
                    : 'В путешествии пока нет расходов'}
              </p>
            </div>
          ) : (
            <div className="expenses-list">

              {filteredExpenses.map(expense => (
                <article
                  className="expense-item"
                  key={expense.id}
                >

                  <div className="expense-item-icon">
                    <Receipt size={23} />
                  </div>

                  <div className="expense-item-info">

                    <strong>
                      {expense.description ||
                        getCategoryName(expense.category_id)}
                    </strong>

                    <span>
                      {getCategoryName(expense.category_id)}
                      {' · '}
                      {formatDate(expense.spent_on)}
                    </span>

                  </div>

                  <strong className="expense-item-amount">
                    {formatMoney(expense.amount, currency)}
                  </strong>

                  {canEdit && (
                    <div className="expense-item-actions">

                      <button
                        className="expense-icon-button"
                        onClick={() => openEdit(expense)}
                        disabled={busy}
                        aria-label="Редактировать расход"
                      >
                        <Pencil size={18} />
                      </button>

                      <button
                        className="expense-icon-button expense-delete"
                        onClick={() => handleDelete(expense.id)}
                        disabled={busy}
                        aria-label="Удалить расход"
                      >
                        <Trash2 size={18} />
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

export default TripExpenses