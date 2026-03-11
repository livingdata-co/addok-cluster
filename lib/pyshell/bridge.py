import sys, json

from addok.config import config
from addok.core import reverse, search
import addok.helpers.results as _results_module

config.load()

# Search budget: cap collector pipeline time to prevent slow queries
import time as _time
import os as _os
from addok.core import Search as _Search

_SEARCH_BUDGET_MS = int(_os.environ.get('ADDOK_SEARCH_BUDGET_MS', '200'))

_original_search_call = _Search.__call__
_original_search_intersect = _Search.intersect

def _budgeted_search_call(self, *args, **kwargs):
  self._search_start = _time.monotonic()
  self._budget_hit = False
  return _original_search_call(self, *args, **kwargs)

def _budgeted_intersect(self, keys, limit=0):
  if _SEARCH_BUDGET_MS > 0 and hasattr(self, '_search_start'):
    elapsed_ms = (_time.monotonic() - self._search_start) * 1000
    if elapsed_ms > _SEARCH_BUDGET_MS and self.bucket:
      if not self._budget_hit:
        self._budget_hit = True
        print(f"SEARCH_BUDGET: {elapsed_ms:.0f}ms > {_SEARCH_BUDGET_MS}ms, bucket={len(self.bucket)} | q={getattr(self, 'query', '?')}", file=sys.stderr)
      return set()
  return _original_search_intersect(self, keys, limit)

if _SEARCH_BUDGET_MS > 0:
  _Search.__call__ = _budgeted_search_call
  _Search.intersect = _budgeted_intersect
  import sys as _sys
  print(f"PATCHED Search with budget={_SEARCH_BUDGET_MS}ms", file=_sys.stderr)

# Monkey-patch compare_ngrams with optimized pure Python implementation (x3 faster)
# Same algorithm as ngram.NGram.compare(s1, s2, N=2, pad_len=0) but avoids
# re-creating NGram objects on every call.
def _fast_compare_ngrams(left, right, N=2, pad_len=0):
  left = str(left)
  right = str(right)
  l1, l2 = len(left), len(right)
  if l1 == 1 and l2 == 1:
    return 1.0 if left == right else 0.0
  if l1 < N or l2 < N:
    return 1.0 if left == right else 0.0
  n1 = l1 - N + 1
  n2 = l2 - N + 1
  c1 = {}
  for i in range(n1):
    bg = left[i:i+N]
    c1[bg] = c1.get(bg, 0) + 1
  samegrams = 0
  for i in range(n2):
    bg = right[i:i+N]
    cnt = c1.get(bg, 0)
    if cnt > 0:
      samegrams += 1
      c1[bg] = cnt - 1
  allgrams = n1 + n2 - samegrams
  if allgrams == 0:
    return 1.0
  return float(samegrams) / allgrams

_results_module.compare_ngrams = _fast_compare_ngrams

sys.stdout.flush()

def prepare_params(params):
  q = params['q'] if 'q' in params.keys() else None
  autocomplete = params['autocomplete'] if 'autocomplete' in params.keys() else False
  lon = params['lon'] if 'lon' in params.keys() else None
  lat = params['lat'] if 'lat' in params.keys() else None
  filters = params['filters'] if 'filters' in params.keys() else {}
  limit = params['limit'] if 'limit' in params.keys() else 5
  return q, autocomplete, lon, lat, filters, limit

def execute_geocode(params):
  q, autocomplete, lon, lat, filters, limit = prepare_params(request['params'])

  if q is None:
    raise Exception('q must not be empty')

  results = search(
    q,
    limit=limit,
    autocomplete=autocomplete,
    lon=lon,
    lat=lat,
    **filters
  )
  return results

def execute_reverse(params):
  q, autocomplete, lon, lat, filters, limit = prepare_params(request['params'])
  results = reverse(
    limit=limit,
    lon=lon,
    lat=lat,
    **filters
  )
  return results

for line in sys.stdin:
  if line.startswith('PING?'):
    print('PONG!')
    sys.stdout.flush()
    continue

  if not line.startswith('{'):
    continue

  request = json.loads(line)

  if 'reqId' not in request.keys():
    continue

  reqId = request['reqId']

  try:
    if 'operation' not in request.keys() or request['operation'] not in ['geocode', 'reverse']:
      raise Exception('operation not found')

    operation = request['operation']

    if operation == 'geocode':
      results = execute_geocode(request['params'])

    if operation == 'reverse':
      results = execute_reverse(request['params'])

    print(json.dumps({
      "results": [r.format() for r in results],
      "reqId": reqId
    }))
  except Exception as e:
    print(json.dumps({
      "error": "{0}".format(e),
      "reqId": reqId
    }))
  sys.stdout.flush()
