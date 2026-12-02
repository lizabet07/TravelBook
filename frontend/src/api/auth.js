
import { request } from './client'

export function register(data) {
  return request('/auth/register', {
    method: 'POST',
    data
  })
}

export function login(data) {
  return request('/auth/login', {
    method: 'POST',
    data,
    cookie: true
  })
}

export function getProfile(token) {
  return request('/users/me', { token })
}

export function refresh() {
  return request('/auth/refresh', {
    method: 'POST',
    cookie: true
  })
}

export function logout() {
  return request('/auth/logout', {
    method: 'POST',
    cookie: true
  })
}
