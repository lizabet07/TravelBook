import { request } from './client'

// Получение всего избранного

export async function getFavorites(token) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const page = await request(
      `/favorites?limit=${limit}&offset=${offset}`,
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

// Добавление в избранное

export function addFavorite(token, attractionId) {
  return request(
    `/favorites/${encodeURIComponent(String(attractionId))}`,
    {
      method: 'PUT',
      token
    }
  )
}

// Удаление из избранного

export function removeFavorite(token, attractionId) {
  return request(
    `/favorites/${encodeURIComponent(String(attractionId))}`,
    {
      method: 'DELETE',
      token
    }
  )
}