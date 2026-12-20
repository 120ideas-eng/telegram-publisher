import ast
import types
from pathlib import Path

source = ast.parse(Path('publisher.py').read_text(encoding='utf-8'))
cls = next(n for n in source.body if isinstance(n, ast.ClassDef) and n.name == 'LimitedHTTPClient')
module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))

class FakeError(Exception):
    def __init__(self, status):
        self.response = types.SimpleNamespace(status_code=status)

class Clock:
    def __init__(self): self.now = 100.0; self.sleeps = []
    def monotonic(self): return self.now
    def sleep(self, seconds): self.sleeps.append(seconds); self.now += seconds

class QuotaBase:
    def __init__(self, *args, **kwargs): self.calls = 0
    def request(self, *args, **kwargs):
        self.calls += 1
        if self.calls < 3: raise FakeError(429)
        return 'ok'

clock = Clock()
namespace = {'gspread': types.SimpleNamespace(HTTPClient=QuotaBase), 'APIError': FakeError, 'time': clock}
exec(compile(module, 'rate_limit', 'exec'), namespace)
client = namespace['LimitedHTTPClient']()
assert client.request('get') == 'ok' and client.calls == 3
assert any(seconds >= 2 for seconds in clock.sleeps)

class DeniedBase(QuotaBase):
    def request(self, *args, **kwargs):
        self.calls += 1
        raise FakeError(403)

clock = Clock()
namespace = {'gspread': types.SimpleNamespace(HTTPClient=DeniedBase), 'APIError': FakeError, 'time': clock}
exec(compile(module, 'rate_limit', 'exec'), namespace)
client = namespace['LimitedHTTPClient']()
try:
    client.request('get')
except FakeError as exc:
    assert exc.response.status_code == 403 and client.calls == 1
else:
    raise AssertionError('Access denial must not be retried')
print('✓ Проверены ограничение запросов и обработка ошибок Google')
