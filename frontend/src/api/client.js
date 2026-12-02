
const API_URL =
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'

export async function request(
  path,
  { method = 'GET', data, token, cookie = false } = {}
) {
  const headers = {}

  if (data !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  if (cookie) {
    headers['X-CSRF-Protection'] = '1'
  }

  const response = await fetch(`${API_URL}/api/v1${path}`, {
    method,
    headers,
    credentials: cookie ? 'include' : 'omit',
    body: data === undefined ? undefined : JSON.stringify(data)
  })

  if (response.status === 204) return

  const payload = await response.json()

  if (!response.ok) {
    throw Object.assign(
      new Error(payload.error?.message || 'Ошибка сервера'),
      {
        status: response.status,
        code: payload.error?.code,
        retryAfter: response.headers.get('Retry-After')
      }
    )
  }

  return payload
}
