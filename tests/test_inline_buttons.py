import os
import sys
import unittest
from types import SimpleNamespace as S
sys.path.insert(0,'.')
from inline_buttons import BUTTON_KEYS, button_config, bot_settings, markup_matches, has_config, has_markup, url_sig, button_style, style_name
from explicit_actions import row_matches

class Buttons(unittest.TestCase):
    def config(self,*vals):
        return dict(zip(BUTTON_KEYS,vals))
    def message(self,*buttons):
        return S(reply_markup=S(rows=[S(buttons=[b]) for b in buttons]))
    def test_config(self):
        self.assertEqual(button_config({}),())
        self.assertEqual(button_config(self.config('One','https://example.com')), (('One','https://example.com'),))
        self.assertEqual(len(button_config(self.config('One','https://example.com','Two','https://t.me/example'))), 2)
        for vals in [('One',''),('','https://example.com'),('','','Two','https://example.com'),('One','file:///x'),('One','https://a:b@example.com'),('One','https://example.com','One','https://example.com/')]:
            with self.subTest(vals=vals),self.assertRaises(ValueError):
                button_config(self.config(*vals))
    def test_markup(self):
        p=(('One','https://example.com'),('Two','https://t.me/example'))
        a=S(text='One',url='https://example.com/')
        b=S(text='Two',type=S(url='https://t.me/example'))
        self.assertTrue(markup_matches(self.message(a,b),p))
        self.assertFalse(markup_matches(self.message(b,a),p))
        self.assertFalse(markup_matches(self.message(a),p))
        self.assertFalse(markup_matches(self.message(a,b,b),p))
        self.assertFalse(markup_matches(self.message(a,S(text='Two',type=S(url='https://t.me/other'))),p))
        self.assertTrue(markup_matches(self.message(a,b),()))
        self.assertTrue(has_markup(self.message(a)))
    def test_styles(self):
        self.assertEqual(button_style('https://myberlin.online/calendar'), 'success')
        self.assertEqual(button_style('https://www.myberlin.online/shopping'), 'primary')
        self.assertIsNone(button_style('https://t.me/myBerlin_online'))
        self.assertEqual(button_style('https://myberlin.online/calendar',danger=True),'danger')
        p=(('Site','https://myberlin.online/shopping'),('Calendar','https://myberlin.online/calendar'))
        a=S(text=p[0][0],url=p[0][1],style=S(bg_primary=True))
        b=S(text=p[1][0],url=p[1][1],style=S(bg_success=True))
        self.assertTrue(markup_matches(self.message(a,b),p,check_style=True))
        b.style=None
        self.assertFalse(markup_matches(self.message(a,b),p,check_style=True))
        self.assertTrue(markup_matches(self.message(a,b),p))
    def test_url(self):
        self.assertEqual(url_sig('https://EXAMPLE.COM'),url_sig('https://example.com:443/'))
        self.assertNotEqual(url_sig('https://example.com?a=1'),url_sig('https://example.com?a=2'))
        self.assertNotEqual(url_sig('https://example.com/a'),url_sig('https://example.com/a/'))
        self.assertIsNone(url_sig('https://example.com/\n'))
    def test_row_race(self):
        from explicit_actions import KEYS
        row=dict.fromkeys(KEYS,'')
        row['ID']='1'
        row[BUTTON_KEYS[0]]='One'
        row[BUTTON_KEYS[1]]='https://example.com'
        values=[row[k] for k in KEYS]
        sh=S(row_values=lambda _: values)
        self.assertTrue(row_matches(sh,2,row))
        values[11]='https://other.example'
        self.assertFalse(row_matches(sh,2,row))
    def test_bot_config(self):
        from unittest.mock import patch
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(ValueError): bot_settings()
        with patch.dict(os.environ,{'PUBLISHER_INLINE_BOT_TOKEN':'fake','PUBLISHER_INLINE_BOT_USERNAME':'publisher_button_test_bot'},clear=True):
            with self.assertRaises(ValueError): bot_settings()
        with patch.dict(os.environ,{'PUBLISHER_INLINE_BOT_TOKEN':'fake','PUBLISHER_INLINE_BOT_USERNAME':'@production_bot'},clear=True):
            self.assertEqual(bot_settings(),('fake','production_bot'))



# The existing regression suite covers legacy send. Additional full-entry routing
# scenarios below use only fake Sheets/Telegram and a fake async inline sender.
import contextlib,io,runpy,types,asyncio
import test_publisher as base
import inline_buttons
base.HEADERS = base.HEADERS + ['Действие'] + list(BUTTON_KEYS)
class Sheet(base.Worksheet):
    col_count=14
    def update_note(self,cell,reason): self.note=reason
class Client(base.Client):
    @property
    def loop(self): return test_loop
    def get_entity(self,name):
        if name == 'production_bot':
            return S(id=444,bot=True,username=name)
        return super().get_entity(name)
test_loop=asyncio.new_event_loop()
sys.modules['telethon.sync'].TelegramClient=Client

async def fake_inline(user,channel,content,photo,target,entities,pairs,validate,entity_signature):
    assert validate()
    image=S(id=321)
    msg=S(id=61,message=content,date=target,photo=image,media=image,entities=entities,
          reply_markup=S(rows=[S(buttons=[S(text=a,type=S(url=b))]) for a,b in pairs]) if pairs else None,
          via_bot_id=444)
    base.state.queue.append(msg)
    base.state.inline_calls += 1
    return msg
inline_buttons.send_inline_photo=fake_inline

def entry(vals, status='Готов', queue=None, tid='', action='', content=None):
    st=base.State();base.state=st;st.inline_calls=0
    st.queue=list(queue or [])
    row=['7','01.01.2099','05:30:00',base.TEXT if content is None else content,'HorizontHilfe',status,tid,'','https://drive.google.com/file/d/x/view',action]+list(vals)
    sh=Sheet(row)
    sys.modules['gspread'].authorize=lambda credentials,**kw:S(open_by_key=lambda key:sh)
    os.environ['PUBLISHER_INLINE_BOT_TOKEN']='fake'
    os.environ['PUBLISHER_INLINE_BOT_USERNAME']='production_bot'
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path('publisher.py',run_name='__main__')
    return sh,st

one=['One','https://example.com','','']
two=['One','https://example.com','Two','https://t.me/example']
sh,st=entry(one)
assert st.inline_calls==1 and not st.sent and sh.row[5:7]==['Запланировано','61']
sh,st=entry(two)
assert st.inline_calls==1 and not st.sent and sh.row[5:7]==['Запланировано','61']
existing=st.queue[0]
sh,st=entry(two,status='Отправляется',queue=[existing])
assert st.inline_calls==0 and not st.sent and sh.row[5:7]==['Запланировано','61']
sh,st=entry(two,status='Готов',queue=[existing])
assert st.inline_calls==0 and not st.sent and sh.row[5]=='Ошибка'
sh,st=entry(['One','','',''])
assert st.inline_calls==0 and not st.sent and sh.row[5]=='Ошибка'
existing.message='unmodified'
sh,st=entry(two,status='Запланировано',queue=[existing],tid='61')
assert st.inline_calls==0 and not st.sent and existing.message=='unmodified' and sh.row[5:7]==['Запланировано','61']
sh,st=entry(['','','',''],status='Запланировано',queue=[existing],tid='61')
assert st.inline_calls==0 and not st.sent and existing.message=='unmodified'
quiz = '🎯 Вопрос\n\nНажми, чтобы раскрыть ответ:\n✅ Ответ\nОбъяснение\n\n🧮 @Налоги_de\nПодпись'
original_cell=base.CELL
try:
    base.CELL={'formattedValue':quiz,'effectiveFormat':{'textFormat':{}}}
    sh,st=entry(['','','',''],content=quiz)
    assert st.inline_calls==1 and not st.sent and sh.row[5:7]==['Запланировано','61']
    scheduled=st.queue[0]
    assert scheduled.via_bot_id==444 and scheduled.reply_markup is None
    assert inline_buttons.uses_spoiler(scheduled.entities)
    sh,st=entry(['','','',''], status='Отправляется',queue=[scheduled],content=quiz)
    assert st.inline_calls==0 and not st.sent and sh.row[5:7]==['Запланировано','61']
    scheduled.via_bot_id=555
    sh,st=entry(['','','',''],status='Отправляется',queue=[scheduled],content=quiz)
    assert st.inline_calls==0 and not st.sent and sh.row[5]=='Ошибка'
    sh,st=entry(['','','',''],status='Запланировано',queue=[scheduled],tid='61',content=quiz)
    assert st.inline_calls==0 and not st.sent and sh.row[5:7]==['Запланировано','61']
    sh,st=entry(one,content=quiz)
    assert st.inline_calls==0 and not st.sent and sh.row[5]=='Ошибка'
finally:
    base.CELL=original_cell
test_loop.close()
print('✓ Spoiler requires attributed bot, no buttons, never direct fallback')
print('✓ Button opt-in, invalid input, interrupted recovery, duplicate and scheduled edit safeguards')

if __name__=='__main__': unittest.main()
