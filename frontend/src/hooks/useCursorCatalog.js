import { useEffect, useRef, useState } from 'react'
import { getCatalogPage } from '../api/catalog'
import { appendUnique, validateNextCursor } from '../api/cursor'

const empty = { items: [], nextCursor: null, loading: true, error: '' }

// A new session is created for each tab/filter combination; its old requests
// cannot overwrite a newer search. Only one request per session is in flight.
export default function useCursorCatalog(kind, filters) {
  const key = JSON.stringify([kind, filters])
  const [state, setState] = useState({ ...empty, key: null })
  const session = useRef(null)
  const sentinel = useRef(null)

  useEffect(() => {
    const [pageKind, pageFilters] = JSON.parse(key)
    const controller = new AbortController()
    let cursor = null
    let hasMore = true
    let busy = false
    let items = []

    async function load() {
      if (busy || !hasMore || controller.signal.aborted) return
      busy = true
      // The first request is already represented by the derived loading state.
      if (cursor != null) {
        setState(previous => previous.key === key
          ? { ...previous, loading: true, error: '' }
          : previous)
      }
      try {
        const page = await getCatalogPage(
          pageKind, { ...pageFilters, limit: 12, cursor }, controller.signal
        )
        if (controller.signal.aborted) return
        validateNextCursor(cursor, page)
        items = appendUnique(items, page.items)
        cursor = page.next_cursor
        hasMore = cursor != null
        setState({ key, items, nextCursor: cursor, loading: false, error: '' })
      } catch {
        if (!controller.signal.aborted) {
          setState({ key, items, nextCursor: cursor, loading: false,
            error: 'Не удалось загрузить каталог. Проверь подключение к серверу.' })
        }
      } finally {
        busy = false
      }
    }

    session.current = {
      load,
      updateItem(updated) {
        if (pageKind !== 'attractions') return
        items = items.map(item => item.id === updated.id ? updated : item)
        setState(previous => previous.key === key ? { ...previous, items } : previous)
      },
    }
    // Debounce typed filters and cancel superseded HTTP requests.
    const timer = window.setTimeout(load, 200)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
      session.current = null
    }
  }, [key])

  const current = state.key === key ? state : empty

  useEffect(() => {
    const target = sentinel.current
    if (!target || current.loading || current.error || current.nextCursor == null) return

    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) session.current?.load()
    }, { rootMargin: '250px' })
    observer.observe(target)
    return () => observer.disconnect()
  }, [key, current.loading, current.error, current.nextCursor])

  return {
    ...current,
    sentinel,
    retry() {
      setState(previous => previous.key === key
        ? { ...previous, loading: true, error: '' }
        : previous)
      session.current?.load()
    },
    updateItem(updated) {
      session.current?.updateItem(updated)
    },
  }
}
