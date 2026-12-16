
import { request } from './client'

export function getTrips(token, filters = {}) {
  const params = new URLSearchParams()

  Object.entries(filters).forEach(([key, value]) => {
    if (value !== '' && value != null) {
      params.set(key, value)
    }
  })

  const query = params.toString()

  return request(`/trips${query ? `?${query}` : ''}`, {
    token
  })
}

export function getTrip(token, id) {
  return request(`/trips/${id}`, {
    token
  })
}

export function getTripForEdit(token, id) {
  return request(`/trips/${id}`, {
    token,
    includeMeta: true
  })
}

export function createTrip(token, data) {
  return request('/trips', {
    method: 'POST',
    token,
    data
  })
}

export function updateTrip(token, id, data, etag) {
  return request(`/trips/${id}`, {
    method: 'PATCH',
    token,
    data,
    etag
  })
}

export function deleteTrip(token, id) {
  return request(`/trips/${id}`, {
    method: 'DELETE',
    token
  })
}
export async function getTripMap(token, id) {
  const attractions = []
  const limit = 100

  let offset = 0
  let result

  while (true) {
    const page = await request(
      `/trips/${id}/map?limit=${limit}&offset=${offset}`,
      { token }
    )

    result = page

    attractions.push(...page.attractions.items)

    offset += page.attractions.items.length

    if (
      page.attractions.items.length === 0 ||
      offset >= page.attractions.total
    ) {
      break
    }
  }

  return {
    ...result,
    attractions: {
      ...result.attractions,
      items: attractions
    }
  }
}
export function exportTripPdf(token, tripId) {
  return request(
    `/trips/${tripId}/export/pdf`,
    {
      token,
      responseType: 'blob'
    }
  )
}