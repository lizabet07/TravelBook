
import { request } from './client'

// Получение списка фотографий путешествия
export function getTripPhotos(
  token,
  tripId,
  limit = 20,
  offset = 0
) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset)
  })

  return request(
    `/trips/${tripId}/photos?${params}`,
    {
      token
    }
  )
}

// Загрузка фотографии
export function uploadTripPhoto(
  token,
  tripId,
  file,
  caption = ''
) {
  const formData = new FormData()

  formData.append('file', file)

  if (caption.trim()) {
    formData.append('caption', caption.trim())
  }

  return request(
    `/trips/${tripId}/photos`,
    {
      method: 'POST',
      token,
      data: formData
    }
  )
}

// Получение содержимого фотографии
export function getTripPhotoContent(
  token,
  tripId,
  photoId
) {
  return request(
    `/trips/${tripId}/photos/${photoId}/content`,
    {
      token,
      responseType: 'blob'
    }
  )
}

// Удаление фотографии
export function deleteTripPhoto(
  token,
  tripId,
  photoId
) {
  return request(
    `/trips/${tripId}/photos/${photoId}`,
    {
      method: 'DELETE',
      token
    }
  )
}
