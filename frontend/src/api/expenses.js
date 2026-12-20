
import { request } from './client'

// Получение категорий расходов

export async function getExpenseCategories(token) {
  const result = await request(
    '/expense-categories',
    { token }
  )

  // Сейчас Backend возвращает обычный массив

  if (Array.isArray(result)) {
    return result
  }

  // Поддержка пагинации по исходному контракту

  const items = [...result.items]
  let offset = items.length

  while (offset < result.total) {
    const page = await request(
      `/expense-categories?limit=100&offset=${offset}`,
      { token }
    )

    if (page.items.length === 0) break

    items.push(...page.items)
    offset += page.items.length
  }

  return items
}

// Получение расходов путешествия

export async function getExpenses(
  token,
  tripId,
  categoryId
) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const params = new URLSearchParams({
      limit: String(limit),
      offset: String(offset)
    })

    if (categoryId != null && categoryId !== '') {
      params.set('category_id', String(categoryId))
    }

    const page = await request(
      `/trips/${tripId}/expenses?${params}`,
      { token }
    )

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

// Создание расхода

export function createExpense(token, tripId, data) {
  return request(
    `/trips/${tripId}/expenses`,
    {
      method: 'POST',
      token,
      data
    }
  )
}

// Редактирование расхода

export function updateExpense(
  token,
  tripId,
  expenseId,
  data
) {
  return request(
    `/trips/${tripId}/expenses/${expenseId}`,
    {
      method: 'PATCH',
      token,
      data
    }
  )
}

// Удаление расхода

export function deleteExpense(
  token,
  tripId,
  expenseId
) {
  return request(
    `/trips/${tripId}/expenses/${expenseId}`,
    {
      method: 'DELETE',
      token
    }
  )
}

// Общая статистика расходов путешествия

export function getExpenseSummary(token, tripId) {
  return request(
    `/trips/${tripId}/expense-summary`,
    { token }
  )
}
