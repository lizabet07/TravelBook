
export const API_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://127.0.0.1:8000'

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
    retryAuth = true
  } = {}
) {

  function send(accessToken) {
    const headers = {}

    if (data !== undefined) {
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

    return fetch(`${API_URL}/api/v1${path}`, {
      method,
      headers,
      credentials: cookie ? 'include' : 'omit',
      body: data === undefined
        ? undefined
        : JSON.stringify(data)
    })
  }

  let response = await send(token)

  // Обновляем токен и повторяем запрос при ошибке 401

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

  if (response.status === 204) return

  const payload = await response.json().catch(() => null)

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
    throw new Error('Сервер не вернул ожидаемый JSON')
  }

  return includeMeta
    ? {
        data: payload,
        etag: response.headers.get('ETag')
      }
    : payload
}
