// ID are strings (SQL BIGINT); do not convert to JavaScript Number.
export function appendUnique(items, incoming) {
  const known = new Set(items.map(item => item.id))
  return [...items, ...incoming.filter(item => {
    if (known.has(item.id)) return false
    known.add(item.id)
    return true
  })]
}

export function validateNextCursor(cursor, page) {
  if (page.next_cursor != null && (
    page.items.length === 0 ||
    page.next_cursor !== page.items.at(-1).id ||
    (cursor != null && BigInt(page.next_cursor) <= BigInt(cursor))
  )) {
    throw new Error('Сервер вернул некорректный курсор')
  }
}

export async function collectCursorPages(fetchPage) {
  let items = []
  let cursor = null
  do {
    const page = await fetchPage(cursor)
    validateNextCursor(cursor, page)
    items = appendUnique(items, page.items)
    cursor = page.next_cursor
  } while (cursor != null)
  return items
}
