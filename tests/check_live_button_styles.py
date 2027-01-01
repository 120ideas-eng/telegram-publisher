"""User-requested visible examples; isolated test channel only. Do not edit/delete existing messages."""
import asyncio, io, os, struct, sys, json, zlib
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
from telethon import TelegramClient, types, functions, utils
from telethon.sessions import StringSession
from inline_buttons import markup_matches, send_inline_photo, bot_settings

MARKER='MYBERLIN DEMO 01.01.2027'
CHANNEL='germany_ukraina'
BASE='https://myberlin.online'
def picture(n):
    pal=[((10,39,76),(42,122,198),(232,246,255)),((22,83,65),(69,172,119),(228,253,237)),((88,45,41),(222,142,78),(255,241,210))]
    bg,accent,light=pal[n%3]
    w,h=720,480
    def rgb(x,y):
        if 28<x<692 and 28<y<452:
            if 65<x<655 and 65<y<415:
                if ((x-210)**2+(y-240)**2)<87**2 or ((x-470)**2+(y-240)**2)<63**2: return light
                if n==1 and 200<x<520 and 170<y<310: return accent
                if 320<x<400 and 110<y<370: return accent
            if (x+y+n*120)%240 < 22:return accent
        return bg
    def chunk(t,b):
        return struct.pack('!I',len(b))+t+b+struct.pack('!I',zlib.crc32(t+b)&0xffffffff)
    data=b''.join(b'\0'+b''.join(bytes(rgb(x,y)) for x in range(w)) for y in range(h))
    f=io.BytesIO(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))
    f.name=f'demo-{n}.png'
    return f
def sig(entities):
    return sorted((type(e).__name__,e.offset,e.length,getattr(e,'url','')) for e in entities or [])

def bot_call(token,method,data=None,files=None):
    import requests
    try:
        res=requests.post('https://api.telegram.org/bot'+token+'/'+method,data=data or {},files=files,timeout=25)
        body=res.json()
        if body.get('ok'): return body['result']
        print('BOT API:',method,'HTTP',res.status_code,'code',body.get('error_code'),'description',str(body.get('description',''))[:180])
        return None
    except Exception as exc:
        # Never print exception details or request URL containing bot token.
        print('BOT API transport:',method,type(exc).__name__)
        return None

async def main():
    from telethon.errors import UserNotParticipantError
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        bot=await user.get_input_entity(name)
        me=bot_call(token,'getMe')
        assert me and me['is_bot'] and me['username'].lower()==name and me['id']==bot.user_id
        history=await user.get_messages(peer,limit=60)
        mark=MARKER+' | 5'
        for m in history:
            if mark in (m.message or '') or mark in str(getattr(m,'rich_message',None)):
                print('DEMO RICH EXISTING',m.id,flush=True)
                return
        try:
            p=(await user(functions.channels.GetParticipantRequest(channel=peer,participant=bot))).participant
        except UserNotParticipantError:
            p=None
        if not isinstance(p,types.ChannelParticipantAdmin):
            assert not isinstance(p,types.ChannelParticipantCreator)
            await user(functions.channels.EditAdminRequest(channel=peer,user_id=bot,admin_rights=types.ChatAdminRights(post_messages=True),rank=''))
        p=(await user(functions.channels.GetParticipantRequest(channel=peer,participant=bot))).participant
        assert isinstance(p,types.ChannelParticipantAdmin) and p.admin_rights.post_messages is True
        rights=p.admin_rights.to_dict()
        assert not any(v is True for k,v in rights.items() if k not in ('post_messages','other')), 'Unexpected existing rights; no post'
        print('TEST BOT ADMIN VERIFIED: post_messages only',flush=True)
        chat=bot_call(token,'getChat',{'chat_id':'@'+CHANNEL})
        assert chat and chat['id']==utils.get_peer_id(entity) and chat.get('username','').lower()==CHANNEL
        member=bot_call(token,'getChatMember',{'chat_id':str(chat['id']),'user_id':str(me['id'])})
        assert member and member['status']=='administrator' and member['can_post_messages']
        assert not any(v is True for k,v in member.items() if k.startswith('can_') and k not in ('can_post_messages','can_manage_chat')), 'Unexpected bot API rights'
        html=('<h1>'+mark+'</h1><p>Пример таблицы в публикации (условные данные):</p>'
            '<table bordered striped><tr><th>Тема</th><th>Формат</th></tr><tr><td>Экскурсия</td><td>Офлайн</td></tr><tr><td>Лекция</td><td>Онлайн</td></tr><tr><td>Встреча</td><td>Офлайн</td></tr></table>'
            '<h2>Карта Берлина</h2><figure><tg-map lat="52.52" long="13.405" zoom="13"/><figcaption>Пример карты в тексте</figcaption></figure>'
            '<h2>Кнопки внутри поста</h2><p>Подробнее: <tg-button type="url" style="primary" url="https://myberlin.online">Наш сайт</tg-button></p>'
            '<tg-button-row><tg-button type="url" style="primary" url="https://myberlin.online">myBERLIN.online</tg-button><tg-button type="url" url="https://t.me/myBerlin_online">Наш канал</tg-button></tg-button-row>'
            '<hr/><p>Текст после кнопок и разделительной линии.</p>')
        rich={'html':html}
        msg=bot_call(token,'sendRichMessage',{'chat_id':str(chat['id']),'rich_message':json.dumps(rich,ensure_ascii=False),'disable_notification':'true'})
        if not msg: raise RuntimeError('Rich message not confirmed')
        assert msg['chat']['id']==chat['id'] and msg['message_id']
        blocks=msg.get('rich_message',{}).get('blocks',[])
        print('DEMO RICH PUBLISHED',msg['message_id'],'BLOCKS',[b.get('type') for b in blocks],flush=True)
        assert blocks, 'API did not return rich blocks'
    finally:
        await user.disconnect()
asyncio.run(main())
