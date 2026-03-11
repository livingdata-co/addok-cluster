export function createQueue({maxSize} = {}) {
  const _queue = {
    low: [],
    medium: [],
    high: []
  }

  function totalSize() {
    return _queue.high.length + _queue.medium.length + _queue.low.length
  }

  function purgeAborted() {
    for (const priority of ['high', 'medium', 'low']) {
      const kept = []

      for (const item of _queue[priority]) {
        if (item.signal && item.signal.aborted) {
          item.reject(new Error('Aborted'))
        } else {
          kept.push(item)
        }
      }

      _queue[priority] = kept
    }
  }

  return {
    getNext() {
      return _queue.high.shift() || _queue.medium.shift() || _queue.low.shift()
    },

    add(request) {
      const priority = request.priority || 'medium'

      if (!['high', 'medium', 'low'].includes(priority)) {
        throw new Error('Unknown priority: ' + priority)
      }

      if (maxSize && totalSize() >= maxSize) {
        purgeAborted()

        if (totalSize() >= maxSize) {
          return false
        }
      }

      _queue[priority].push({...request, addTime: new Date()})
      return true
    },

    purgeAborted,

    totalSize,

    inspect() {
      return {
        high: _queue.high.length,
        medium: _queue.medium.length,
        low: _queue.low.length
      }
    }
  }
}
