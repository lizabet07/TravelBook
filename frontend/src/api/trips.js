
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
