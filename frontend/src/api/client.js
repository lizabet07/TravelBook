
export const API_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://127.0.0.1:8001'

let recoverToken = null

export function setAuthRecovery(handler) {
  recoverToken = handler
}

export async function request(
  path,
  {
    method = 'GET',
    data,
    token,
    cookie = false,
    etag,
    includeMeta = false,
    retryAuth = true,
    responseType = 'json',
    signal
  } = {}
) {
  function send(accessToken) {
    const headers = {}

    const isFormData =
      typeof FormData !== 'undefined' &&
      data instanceof FormData

    if (data !== undefined && !isFormData) {
      headers['Content-Type'] = 'application/json'
    }

    if (accessToken) {
      headers.Authorization = `Bearer ${accessToken}`
    }

    if (cookie) {
      headers['X-CSRF-Protection'] = '1'
    }

    if (etag) {
      headers['If-Match'] = etag
    }

    return fetch(
      `${API_URL.replace(/\/$/, '')}/api/v1${path}`,
      {
        method,
        signal,
        headers,
        credentials: cookie ? 'include' : 'omit',
        body: data === undefined
          ? undefined
          : isFormData
            ? data
            : JSON.stringify(data)
      }
    )
  }

  let response = await send(token)

  // Обновление токена при ошибке авторизации
  if (
    response.status === 401 &&
    token &&
    !cookie &&
    retryAuth &&
    recoverToken
  ) {
    const nextToken = await recoverToken(token)

    if (nextToken) {
      response = await send(nextToken)
    }
  }

  if (response.status === 204) {
    return
  }

  let payload

  if (response.ok && responseType === 'blob') {
    payload = await response.blob().catch(() => null)
  } else {
    payload = await response.json().catch(() => null)
  }

  if (!response.ok) {
    throw Object.assign(
      new Error(
        payload?.error?.message || 'Ошибка сервера'
      ),
      {
        status: response.status,
        code: payload?.error?.code,
        fields: payload?.error?.fields,
        retryAfter: response.headers.get('Retry-After')
      }
    )
  }

  if (payload === null) {
    throw new Error(
      responseType === 'blob'
        ? 'Сервер не вернул фотографию'
        : 'Сервер не вернул ожидаемый JSON'
    )
  }

  return includeMeta
    ? {
        data: payload,
        etag: response.headers.get('ETag')
      }
    : payload
}
