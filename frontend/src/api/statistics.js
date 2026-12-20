import { request } from './client'

export function getVisitStats(token) {
  return request('/users/me/visit-stats', {
    token
  })
}