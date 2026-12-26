
import { request } from './client'

import { collectCursorPages } from './cursor'

export function getCatalogPage(kind, filters = {}, signal) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== '' && value != null) params.set(key, String(value))
  }
  return request(`/${kind}?${params}`, { signal })
}

// Полные справочники для форм выбора, колеса и других небольших списков.
// Страница каталога использует getCatalogPage, а не эту функцию.
function getAllPages(kind, filters = {}, signal) {
  return collectCursorPages(cursor =>
    getCatalogPage(kind, { ...filters, limit: 100, cursor }, signal)
  )
}

export function getCountries(signal) {
  return getAllPages('countries', {}, signal)
}

export function getCities(countryId, signal) {
  return getAllPages('cities', countryId ? { country_id: countryId } : {}, signal)
}

export function getAttractions(filters = {}) {
  return getAllPages('attractions', filters)
}

export function getAttractionPage(filters) {
  return getCatalogPage('attractions', filters)
}

export function saveAttraction(token, id, data) {
  return request(id ? `/attractions/${id}` : '/attractions', {
    method: id ? 'PATCH' : 'POST',
    token,
    data
  })
}

export function deleteAttraction(token, id) {
  return request(`/attractions/${id}`, { method: 'DELETE', token })
}

export function saveAttractionPhoto(token, id, data) {
  return request(`/attractions/${id}/photo`, { method: 'PUT', token, data })
}

export function deleteAttractionPhoto(token, id) {
  return request(`/attractions/${id}/photo`, { method: 'DELETE', token })
}
