
import { request } from './client'

// Получение всех страниц каталога
async function getAllPages(path, filters = {}) {
  const items = []
  const limit = 100
  let offset = 0

  while (true) {
    const params = new URLSearchParams({
      ...filters,
      limit,
      offset
    })

    const page = await request(
      `${path}?${params.toString()}`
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

// Получение всех стран
export function getCountries() {
  return getAllPages('/countries')
}

// Получение городов выбранной страны
export function getCities(countryId) {
  return getAllPages(
    '/cities',
    countryId ? { country_id: countryId } : {}
  )
}

// Получение достопримечательностей
export function getAttractions(filters = {}) {
  return getAllPages('/attractions', filters)
}

export function getAttractionPage(filters) {
  const query = new URLSearchParams(filters)
  return request(`/attractions?${query}`)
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
