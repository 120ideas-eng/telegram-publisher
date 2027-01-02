import contextlib
import copy
import io
import json
import os
import runpy
import sys
import types
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, '.')


def mod(name):
    m = types.ModuleType(name)
    sys.modules[name] = m
    return m

for name in ['photo_drive', 'telethon', 'telethon.tl', 'telethon.tl.types',
             'telethon.tl.functions', 'telethon.tl.functions.messages',
             'telethon.sync', 'telethon.sessions', 'gspread', 'gspread.exceptions', 'google',
             'google.oauth2', 'google.oauth2.service_account']:
    mod(name)

sys.modules['gspread'].HTTPClient = type('HTTPClient', (), {})
sys.modules['gspread.exceptions'].APIError = type('APIError', (Exception,), {})

class Entity:
    def __init__(self, offset, length, url=None):
        self.offset, self.length = offset, length
        if url is not None:
            self.url = url

for name in ['MessageEntityBold', 'MessageEntityItalic', 'MessageEntityUnderline',
             'MessageEntityStrike', 'MessageEntityTextUrl']:
    setattr(sys.modules['telethon.tl.types'], name, type(name, (Entity,), {}))

class History:
    def __init__(self, peer, hash): self.peer = peer
sys.modules['telethon.tl.functions.messages'].GetScheduledHistoryRequest = History
sys.modules['telethon.sessions'].StringSession = lambda session: session
sys.modules['photo_drive'].find_photo_by_url = lambda link: io.BytesIO(b'image') if link else None
sys.modules['google.oauth2.service_account'].Credentials = types.SimpleNamespace(
    from_service_account_info=lambda *args, **kwargs: object())

HEADERS = ['ID', 'Дата', 'Время', 'Текст', 'Канал', 'Статус', 'Telegram ID', 'Служебное', 'Ссылка на картинку']
TEXT = '😀Bold link!'
CELL = {'formattedValue': TEXT, 'textFormatRuns': [
    {'startIndex': 0}, {'startIndex': 2, 'format': {'bold': True}}, {'startIndex': 6},
    {'startIndex': 7, 'format': {'italic': True, 'link': {'uri': 'https://example.com'}}},
    {'startIndex': 11}], 'effectiveFormat': {'textFormat': {'bold': False}}}

class Worksheet:
    id = 840002
    title = '2. HORIZONT'
    col_count = 9
    def __init__(self, row): self.row = row; self.spreadsheet = self; self.writes = []
    def get_worksheet_by_id(self, sheet_id): assert sheet_id == self.id; return self
    def get_all_records(self, **kwargs): return [copy.deepcopy(dict(zip(HEADERS, self.row)))]
    def get_all_values(self): return [HEADERS, self.row[:]]
    def row_values(self, number): assert number == 2; return self.row[:]
    def acell(self, name):
        col = ord(name[0]) - ord('A')
        return types.SimpleNamespace(value=self.row[col])
    def update_acell(self, name, value):
        col = ord(name[0]) - ord('A'); self.row[col] = value; self.writes.append(name)
    def update(self, range_name, values):
        assert range_name == 'F2:G2'; self.row[5:7] = values[0]; self.writes.append(range_name)
    def batch_update(self, payload): self.writes.append('sort')
    def fetch_sheet_metadata(self, params):
        return {'sheets': [{'properties': {'sheetId': self.id},
                            'data': [{'rowData': [{'values': [copy.deepcopy(CELL)]}]}]}]}

class State:
    def __init__(self): self.queue = []; self.sent = []; self.allowed = True; self.published = []

state = None
class Client:
    def __init__(self, *args): pass
    def connect(self): pass
    def disconnect(self): pass
    def is_user_authorized(self): return True
    def get_entity(self, name): return name
    def get_permissions(self, peer, me):
        return types.SimpleNamespace(is_creator=False, is_admin=state.allowed,
            participant=types.SimpleNamespace(admin_rights=types.SimpleNamespace(post_messages=state.allowed)))
    def __call__(self, request): return types.SimpleNamespace(messages=state.queue[:])
    def iter_messages(self, channel, limit=200, **kwargs): return iter(state.published)
    def send_message(self, channel, content, file, schedule, parse_mode, formatting_entities):
        msg = types.SimpleNamespace(id=42, message=content, date=schedule, photo=file,
                                    entities=formatting_entities, media=file)
        state.sent.append(msg); state.queue.append(msg); return msg
sys.modules['telethon.sync'].TelegramClient = Client

os.environ.update({'GOOGLE_SERVICE_ACCOUNT_JSON': '{}', 'TELEGRAM_SESSION': 'dummy',
                   'TELEGRAM_API_ID': '1', 'TELEGRAM_API_HASH': 'dummy',
                   'PUBLISHER_SHEET_ID': '840002'})


def run_case(channel='HorizontHilfe', allowed=True, published=False, status='Готов', image=True):
    global state
    state = State(); state.allowed = allowed
    row = ['', '01.01.2099', '05:30:00', TEXT, channel, status, '', '', 'https://drive.google.com/file/d/x/view' if image else '']
    sheet = Worksheet(row)
    if published: state.published = [types.SimpleNamespace(message=TEXT)]
    sys.modules['gspread'].authorize = lambda credentials, **kwargs: types.SimpleNamespace(open_by_key=lambda key: sheet)
    caught = None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path('publisher.py', run_name='__main__')
    except Exception as exc:
        caught = exc
    return sheet, state, caught

sheet, st, error = run_case()
assert error is None, repr(error)
assert len(st.sent) == 1 and sheet.row[0] == '1' and sheet.row[5:7] == ['Запланировано', '42']
assert st.sent[0].photo and len(st.sent[0].entities) == 3
sheet, st, error = run_case(channel='wrong')
assert isinstance(error, RuntimeError) and not sheet.writes and not st.sent
sheet, st, error = run_case(allowed=False)
assert isinstance(error, RuntimeError) and not sheet.writes and not st.sent
sheet, st, error = run_case(published=True)
assert error is None and not st.sent and sheet.row[5] == 'Ошибка'
sheet, st, error = run_case(status='Черновик')
assert error is None and not st.sent and sheet.row[5] == 'Черновик'
sheet, st, error = run_case(image=False)
assert error is None and not st.sent and sheet.row[5] == 'Готов'
print('✓ Проверены отправка с оформлением и фото, каналы, права, дубли, черновики и отсутствие картинки')
# Real expandable quiz entities must include marker and answer but not footer.
import ast
from pathlib import Path
source = ast.parse(Path("publisher.py").read_text())
funcs = [x for x in source.body if isinstance(x, ast.FunctionDef)
         and x.name in ("entities_for", "entity_signature", "formatting_matches")]
ns = {}
from rich_text import canonical
ns.update(canonical=canonical)
for name in ("MessageEntityBold", "MessageEntityItalic", "MessageEntityUnderline",
             "MessageEntityStrike", "MessageEntityTextUrl"):
    ns[name] = getattr(sys.modules["telethon.tl.types"], name)
class MessageEntityBlockquote(Entity):
    def __init__(self, offset, length, collapsed=False):
        super().__init__(offset, length)
        self.collapsed = collapsed
sys.modules["telethon.tl.types"].MessageEntityBlockquote = MessageEntityBlockquote
class MessageEntitySpoiler(Entity):
    pass
sys.modules["telethon.tl.types"].MessageEntitySpoiler = MessageEntitySpoiler
ns.update(read_cell=lambda sheet, row: {}, entity_specs=lambda cell, text: [])
exec(compile(ast.Module(body=funcs, type_ignores=[]), "<publisher formatting>", "exec"), ns)
quiz = "🎯 Вопрос\n\nНажми, чтобы раскрыть ответ\n✅ Ответ\n\n📊 @Налоги_de\nПодпись"
ent = ns["entities_for"](None, 2, quiz)
assert len(ent) == 1 and ent[0].collapsed
assert ent[0].offset == len("🎯 Вопрос\n\n".encode("utf-16-le")) // 2
assert ent[0].length == len("Нажми, чтобы раскрыть ответ\n✅ Ответ".encode("utf-16-le")) // 2
assert ns["formatting_matches"](types.SimpleNamespace(entities=ent), ent)
assert not ns["formatting_matches"](types.SimpleNamespace(entities=[MessageEntityBlockquote(ent[0].offset, ent[0].length)]), ent)
try:
    ns["entities_for"](None, 2, "Нажми, чтобы раскрыть ответ\nБез подписи")
except ValueError:
    pass
else:
    raise AssertionError("Malformed quiz should fail closed")
print("✓ Expandable quote: UTF-16, answer-only bounds, collapsed flag verification")

# Colon marker: title and footer stay readable, everything in the answer is hidden.
spoiler_quiz = "🎯 Вопрос\n\nНажми, чтобы раскрыть ответ:\n✅ Ответ\nОбъяснение\n§ 32b EStG\n\n🧮 @Налоги_de\nПодпись"
spoiler = ns["entities_for"](None, 2, spoiler_quiz)
assert len(spoiler) == 1 and isinstance(spoiler[0], MessageEntitySpoiler)
assert spoiler[0].offset == len("🎯 Вопрос\n\nНажми, чтобы раскрыть ответ:\n".encode("utf-16-le")) // 2
assert spoiler[0].length == len("✅ Ответ\nОбъяснение\n§ 32b EStG".encode("utf-16-le")) // 2
assert ns["formatting_matches"](types.SimpleNamespace(entities=spoiler), spoiler)
assert not ns["formatting_matches"](types.SimpleNamespace(entities=[]), spoiler)
assert not ns["formatting_matches"](types.SimpleNamespace(entities=[MessageEntityBlockquote(spoiler[0].offset, spoiler[0].length, collapsed=True)]), spoiler)
from inline_buttons import uses_spoiler
assert uses_spoiler(spoiler) and not uses_spoiler(ent)
print("✓ Spoiler: hidden answer, visible marker and footer, UTF-16, distinct verification")
