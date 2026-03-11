import test from 'ava'
import {createQueue} from '../lib/queue.js'

test('createQueue / unknown priority', t => {
  const q = createQueue()
  t.throws(() => q.add({priority: 'foo'}))
})

test('createQueue / full featured', t => {
  const q = createQueue()
  q.add({value: 50}) // Default to priority: medium
  q.add({value: 100, priority: 'high'})
  q.add({value: 51, priority: 'medium'})
  q.add({value: 52, priority: 'medium'})
  q.add({value: 1, priority: 'low'})
  q.add({value: 101, priority: 'high'})

  t.is(q.getNext().value, 100)
  t.is(q.getNext().value, 101)
  t.is(q.getNext().value, 50)
  t.is(q.getNext().value, 51)
  t.is(q.getNext().value, 52)
  t.is(q.getNext().value, 1)
  t.is(q.getNext(), undefined)
})

test('createQueue / add returns true on success', t => {
  const q = createQueue()
  t.true(q.add({value: 1}))
})

function noop() {}

test('createQueue / maxSize rejects when full', t => {
  const q = createQueue({maxSize: 2})
  t.true(q.add({value: 1, reject: noop}))
  t.true(q.add({value: 2, reject: noop}))
  t.false(q.add({value: 3, reject: noop}))
})

test('createQueue / maxSize purges aborted before rejecting', t => {
  const q = createQueue({maxSize: 2})
  const ac = new AbortController()
  ac.abort()

  const rejected = []
  t.true(q.add({value: 1, signal: ac.signal, reject: err => rejected.push(err)}))
  t.true(q.add({value: 2, reject: noop}))

  // Queue is full (2 items), but one is aborted — purge should free space
  t.true(q.add({value: 3, reject: noop}))
  t.is(rejected.length, 1)
  t.is(q.totalSize(), 2)
})

test('createQueue / totalSize', t => {
  const q = createQueue()
  t.is(q.totalSize(), 0)
  q.add({value: 1, reject: noop})
  q.add({value: 2, priority: 'high', reject: noop})
  t.is(q.totalSize(), 2)
  q.getNext()
  t.is(q.totalSize(), 1)
})

test('createQueue / purgeAborted', t => {
  const q = createQueue()
  const ac1 = new AbortController()
  const ac2 = new AbortController()

  const rejected = []
  q.add({value: 1, signal: ac1.signal, reject: err => rejected.push(err)})
  q.add({value: 2, reject: noop})
  q.add({value: 3, signal: ac2.signal, reject: err => rejected.push(err)})

  ac1.abort()
  ac2.abort()
  q.purgeAborted()

  t.is(q.totalSize(), 1)
  t.is(rejected.length, 2)
  t.is(q.getNext().value, 2)
})

test('createQueue / no maxSize means unlimited', t => {
  const q = createQueue()
  for (let i = 0; i < 1000; i++) {
    t.true(q.add({value: i, reject: noop}))
  }

  t.is(q.totalSize(), 1000)
})
