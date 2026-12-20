
import { request } from './client'

async function getAllItems(path, token) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const page = await request(
      `${path}?limit=${limit}&offset=${offset}`,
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

// План путешествия

export function getPlanItems(token, tripId) {
  return getAllItems(
    `/trips/${tripId}/plan-items`,
    token
  )
}

export function createPlanItem(token, tripId, data) {
  return request(`/trips/${tripId}/plan-items`, {
    method: 'POST',
    token,
    data
  })
}

export function updatePlanItem(token, tripId, itemId, data) {
  return request(
    `/trips/${tripId}/plan-items/${itemId}`,
    {
      method: 'PATCH',
      token,
      data
    }
  )
}

export function deletePlanItem(token, tripId, itemId) {
  return request(
    `/trips/${tripId}/plan-items/${itemId}`,
    {
      method: 'DELETE',
      token
    }
  )
}

// Список вещей

export function getPackingItems(token, tripId) {
  return getAllItems(
    `/trips/${tripId}/packing-items`,
    token
  )
}

export function createPackingItem(token, tripId, data) {
  return request(`/trips/${tripId}/packing-items`, {
    method: 'POST',
    token,
    data
  })
}

export function updatePackingItem(token, tripId, itemId, data) {
  return request(
    `/trips/${tripId}/packing-items/${itemId}`,
    {
      method: 'PATCH',
      token,
      data
    }
  )
}

export function deletePackingItem(token, tripId, itemId) {
  return request(
    `/trips/${tripId}/packing-items/${itemId}`,
    {
      method: 'DELETE',
      token
    }
  )
}
