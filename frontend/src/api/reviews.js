import { request } from './client'

export async function getReviews(attractionId) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const page = await request(
      `/attractions/${attractionId}/reviews?limit=${limit}&offset=${offset}`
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

export function createReview(token, attractionId, data) {
  return request(
    `/attractions/${attractionId}/reviews`,
    {
      method: 'POST',
      token,
      data
    }
  )
}

export function updateReview(token, reviewId, data) {
  return request(`/reviews/${reviewId}`, {
    method: 'PATCH',
    token,
    data
  })
}

export function deleteReview(token, reviewId) {
  return request(`/reviews/${reviewId}`, {
    method: 'DELETE',
    token
  })
}