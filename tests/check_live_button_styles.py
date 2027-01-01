"""One requested native expandable answer in the isolated test channel only."""
import asyncio, json, os, sys
sys.path.insert(0,'.')
from telethon import TelegramClient, types, utils
from telethon.sessions import StringSession
from inline_buttons import bot_settings
CHANNEL='germany_ukraina'
MARK='Нажми, чтобы раскрыть ответ'
HTML="<h2>🧩 Субботняя викторина</h2><p>Светлана – индивидуальный предприниматель. Она перечислила 500 € со своего предпринимательского банковского счёта на счёт PayPal Business.</p><p>Как классифицировать эту операцию?</p><ul><li>Betriebsausgabe</li><li>Betriebseinnahme</li><li>Geldtransit</li></ul><details><summary>Нажми, чтобы раскрыть ответ</summary><p>✅ <b>Geldtransit</b></p><p>Перевод между двумя счетами одного предприятия не увеличивает и не уменьшает прибыль.</p><p><i>Betriebsausgabe</i> – предпринимательский расход.<br/><i>Betriebseinnahme</i> – предпринимательский доход.<br/><i>Geldtransit</i> – перемещение средств между собственными счетами.</p><p>Источник: <a href=\"https://help.lexware.de/de-form/articles/548145-geldtransit-umbuchungen-zwischen-bankkonto-kreditkarte-paypal-und-kasse-buchen\">Lexware – Geldtransit</a>.</p></details>"
def call(token,method,data):
    import requests
    try:
        r=requests.post('https://api.telegram.org/bot'+token+'/'+method,data=data,timeout=25)
        b=r.json()
        if b.get('ok'): return b['result']
        print('RICH API REJECTED code',b.get('error_code'),flush=True)
    except Exception as exc:
        print('RICH API TRANSPORT STOP',type(exc).__name__,'no retry',flush=True)
    return None
async def main():
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        original=await user.get_messages(peer,ids=4552)
        assert original and original.id==4552 and MARK in str(getattr(original,'rich_message',None)) and 'Geldtransit' in str(getattr(original,'rich_message',None))
        chat=call(token,'getChat',{'chat_id':'@'+CHANNEL})
        assert chat and chat['id']==utils.get_peer_id(entity) and chat.get('username','').lower()==CHANNEL
        msg=call(token,'editMessageText',{'chat_id':str(chat['id']),'message_id':4552,'rich_message':json.dumps({'html':HTML},ensure_ascii=False)})
        assert msg and msg['chat']['id']==chat['id'] and msg['message_id']==4552
        blocks=msg.get('rich_message',{}).get('blocks',[])
        assert blocks and any(b.get('type')=='details' or 'details' in str(b.get('type','')).lower() for b in blocks)
        assert 'Lexware' in str(blocks) and 'Субботняя викторина' in str(blocks)
        print('QUIZ SOURCE AND TITLE VERIFIED',msg['message_id'],'blocks',[b.get('type') for b in blocks],flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
