"""Exercise the normal publisher.py entry point with fake Telegram and Sheets."""
import contextlib
import io
import runpy
import sys
import types
from datetime import datetime
from zoneinfo import ZoneInfo

# Reuse the repository's existing full-entry mocks and regression cases.
import test_publisher as base

class Request:
    def __init__(self, **kwargs): self.__dict__.update(kwargs)

class Upload(Request): pass
class Edit(Request): pass
class Delete(Request): pass
class NotModified(Exception): pass
class DeleteAck(Request): pass

module = sys.modules['telethon.tl.functions.messages']
module.UploadMediaRequest = Upload
module.EditMessageRequest = Edit
module.DeleteScheduledMessagesRequest = Delete
sys.modules['telethon.tl.types'].InputMediaUploadedPhoto = Request
sys.modules['telethon.tl.types'].UpdateDeleteScheduledMessages = DeleteAck
sys.modules['telethon'].utils = types.SimpleNamespace(get_input_media=lambda m: m)
base.mod('telethon.errors').MessageNotModifiedError = NotModified
base.HEADERS = base.HEADERS + ['Действие']

class Worksheet(base.Worksheet):
    col_count = 10
    def __init__(self, row): super().__init__(row); self.sort = None
    def batch_update(self, payload):
        if isinstance(payload, list):
            for change in payload:
                col = ord(change['range'][0]) - ord('A')
                vals = change['values'][0]
                self.row[col:col+len(vals)] = vals
            self.writes.append('action')
        else:
            self.sort = payload['requests'][1]['sortRange']['range']
            self.writes.append('sort')

class Client(base.Client):
    def send_message(self, *args, **kwargs):
        msg = super().send_message(*args, **kwargs)
        msg.id = 99
        return msg
    def upload_file(self, photo):
        assert photo.read() == b'image'
        return 'uploaded'
    def __call__(self, request):
        st = base.state
        if isinstance(request, Upload):
            assert request.peer == 'HorizontHilfe'
            if st.fail_upload: raise OSError('upload failed')
            return types.SimpleNamespace(photo=types.SimpleNamespace(id=789))
        if isinstance(request, Edit):
            assert request.peer == 'HorizontHilfe' and request.id == 42
            st.edits += 1
            old = st.queue[0]
            old.message = request.message
            old.date = request.schedule_date
            old.entities = request.entities
            if not st.wrong_photo: old.photo = request.media.photo
            if st.changed: st.sheet.row[9] = 'Снять'
            return types.SimpleNamespace()
        if isinstance(request, Delete):
            assert request.peer == 'HorizontHilfe' and request.id == [42]
            st.deletes += 1
            st.queue = [m for m in st.queue if m.id not in request.id] if not st.fail_delete else st.queue
            return types.SimpleNamespace(updates=[DeleteAck(messages=request.id, sent_messages=([999] if st.sent_on_delete else None))])
        return super().__call__(request)

sys.modules['telethon.sync'].TelegramClient = Client


def run(action, *, status='Запланировано', target='01.01.2099', telegram_id='42',
        absent=False, fail_upload=False, wrong_photo=False, fail_delete=False,
        changed=False, near=False, sent_on_delete=False):
    st = base.State(); base.state = st
    st.edits = st.deletes = 0
    st.fail_upload = fail_upload; st.wrong_photo = wrong_photo
    st.fail_delete = fail_delete; st.changed = changed; st.sent_on_delete = sent_on_delete
    st.sheet = Worksheet(['7',target,'05:30:00',base.TEXT,'HorizontHilfe',status,
                     telegram_id,'','https://drive.google.com/file/d/x/view',action])
    if not absent:
        photo = types.SimpleNamespace(id=123)
        date = datetime.now(ZoneInfo('Europe/Berlin')) if near else datetime(2099,1,1,6,tzinfo=ZoneInfo('Europe/Berlin'))
        st.queue = [types.SimpleNamespace(id=42, message='old', date=date, photo=photo, media=photo, entities=[]),
                    types.SimpleNamespace(id=55, message='another', date=date, photo=photo, media=photo, entities=[])]
    sys.modules['gspread'].authorize = lambda credentials, **kw: types.SimpleNamespace(open_by_key=lambda key: st.sheet)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        runpy.run_path('publisher.py', run_name='__main__')
    assert st.sheet.sort['endColumnIndex'] == 10
    if action != "Заменить":
        assert not st.sent
    return st, log.getvalue()

st, log = run('Обновить')
assert st.edits == 1 and not st.deletes and st.sheet.row[5:7] == ['Запланировано', '42'] and st.sheet.row[9] == ''
assert st.queue[0].photo.id == 789 and st.queue[0].message == base.TEXT and st.queue[0].date.hour == 5
assert len(st.queue[0].entities) == 3 and st.queue[1].id == 55
st, log = run('Снять')
assert st.deletes == 1 and not st.edits and [m.id for m in st.queue] == [55]
assert st.sheet.row[5:7] == ['Снято', '42'] and st.sheet.row[9] == ''
for kwargs in ({'fail_upload':True}, {'wrong_photo':True}, {'absent':True}, {'near':True}, {'target':'01.01.2000'}, {'telegram_id':''}, {'status':'Готов'}):
    st, log = run('Обновить', **kwargs)
    assert st.sheet.row[9] == 'Обновить' and 'REVIEW ACTION' in log
st, log = run('Снять', fail_delete=True)
assert st.sheet.row[5] == 'Запланировано' and st.sheet.row[9] == 'Снять' and 'still exists' in log
st, log = run('Снять', sent_on_delete=True)
assert st.sheet.row[9] == 'Снять' and 'no unsent-deletion acknowledgment' in log
st, log = run('Снять', absent=True)
assert st.deletes == 0 and st.sheet.row[9] == 'Снять' and 'manual queue/channel review' in log
st, log = run('Обновить', changed=True)
assert st.sheet.row[9] == 'Снять' and 'row changed after' in log
st, log = run('неизвестно')
assert st.sheet.row[9] == 'неизвестно' and not st.edits and not st.deletes
print('✓ Explicit update/remove, exact photo verification, preserved IDs, failed/missing/changed actions, whole A:J sort and no sends')
st, log = run("Заменить")
assert st.deletes == 1 and not st.edits and len(st.sent) == 1
assert [m.id for m in st.queue] == [55, 99]
assert st.sheet.row[5:7] == ["Запланировано", "99"] and st.sheet.row[9] == ""
for kwargs in ({"absent":True}, {"near":True}, {"fail_delete":True}, {"sent_on_delete":True}):
    st, log = run("Заменить", **kwargs)
    assert not st.sent and st.sheet.row[9] == "Заменить"
print("✓ Replacement deletes only scheduled ID, verifies deletion, sends once, stores new ID; failed proofs never send")
