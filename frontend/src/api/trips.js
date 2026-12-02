
import { request } from './client'

// Получение списка путешествий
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

// Получение одного путешествия
export function getTrip(token, id) {
  return request(`/trips/${id}`, {
    token
  })
}

// Создание путешествия
export function createTrip(token, data) {
  return request('/trips', {
    method: 'POST',
    token,
    data
  })
}

// Редактирование путешествия
export function updateTrip(token, id, data) {
  return request(`/trips/${id}`, {
    method: 'PATCH',
    token,
    data
  })
}

// Удаление путешествия
export function deleteTrip(token, id) {
  return request(`/trips/${id}`, {
    method: 'DELETE',
    token
  })
}
