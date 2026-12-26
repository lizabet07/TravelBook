import { test } from 'node:test'
import assert from 'node:assert/strict'
import { appendUnique, collectCursorPages, validateNextCursor } from '../src/api/cursor.js'

test('collects cursor pages, stops at null, and preserves bigint strings', async () => {
  const ids = ['9007199254740993', '9007199254740994', '9007199254740998']
  const calls = []
  const items = await collectCursorPages(async cursor => {
    calls.push(cursor)
    return cursor === null
      ? { items: ids.slice(0, 2).map(id => ({ id })), next_cursor: ids[1] }
      : { items: [{ id: ids[2] }], next_cursor: null }
  })
  assert.deepEqual(calls, [null, ids[1]])
  assert.deepEqual(items.map(item => item.id), ids)
})

test('drops duplicates across and within pages', () => {
  assert.deepEqual(appendUnique([{ id: '1' }], [{ id: '1' }, { id: '3' }, { id: '3' }]),
    [{ id: '1' }, { id: '3' }])
})

test('rejects a non-advancing or malformed cursor', () => {
  assert.throws(() => validateNextCursor('5', { items: [{ id: '5' }], next_cursor: '5' }))
  assert.throws(() => validateNextCursor(null, { items: [], next_cursor: '5' }))
  assert.throws(() => validateNextCursor(null, { items: [{ id: '6' }], next_cursor: '5' }))
})

test('empty first page ends immediately', async () => {
  let calls = 0
  assert.deepEqual(await collectCursorPages(async () => {
    calls++
    return { items: [], next_cursor: null }
  }), [])
  assert.equal(calls, 1)
})
