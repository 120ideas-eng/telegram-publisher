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
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        history=await user.get_messages(peer,limit=30)
        queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
        if any(MARKER in (m.message or '') for m in list(history)+list(queue)):
            raise RuntimeError('Demo already exists. No duplicate writes.')
        bot=await user.get_entity(name)
        # Native colored buttons, using precisely the tested production transport.
        pairs=(('Открыть сайт',BASE),('Календарь мероприятий',BASE+'/calendar'),('Перейти в канал','https://t.me/myBerlin_online'),('Внимание: пример предупреждения',BASE+'/berlin-life'))
        head='Четыре цвета кнопок в Telegram'
        prefix=MARKER+' | 1\n\n'
        text=prefix+head+'\n\nОбычная публикация с изображением, форматированием и настоящими кнопками.\n\nПодробнее'
        offset=len(text)-len('Подробнее')
        ens=[types.MessageEntityBold(len(prefix),len(head)),types.MessageEntityTextUrl(offset,len('Подробнее'),BASE+'/berlin-life')]
        when=(datetime.now(timezone.utc)+timedelta(seconds=105)).replace(microsecond=0)
        msg=await send_inline_photo(user,peer,text,picture(0),when,ens,pairs,lambda:True,sig,danger_indices=(3,))
        queued=(await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
        assert any(m.id==msg.id and m.message==text and markup_matches(m,pairs,check_style=True,danger_indices=(3,)) for m in queued)
        print('DEMO BUTTONS SCHEDULED',msg.id,when.isoformat(),flush=True)
        # Rich message: real slideshow, collage and inline image in the body.
        # This is a separate Bot API capability; never change channel permissions.
        me=bot_call(token,'getMe')
        assert me and me.get('username','').lower()==name and me.get('id')==bot.id
        chat=bot_call(token,'getChat',{'chat_id':'@'+CHANNEL})
        rich=None
        if chat and chat.get('username','').lower()==CHANNEL and chat.get('id')==utils.get_peer_id(entity):
            member=bot_call(token,'getChatMember',{'chat_id':str(chat['id']),'user_id':str(bot.id)})
            if member and (member.get('status')=='creator' or member.get('can_post_messages')):
                rich_html=('<h1>MYBERLIN DEMO 01.01.2027 | 2</h1><p>Настоящее интерактивное оформление: изображение между абзацами, слайд-шоу и коллаж.</p>'
                    '<h2>Фото внутри материала</h2><img src="tg://photo?id=cover"><p>Текст продолжается после изображения. Это единая публикация.</p>'
                    '<h2>Карусель</h2><tg-slideshow><img src="tg://photo?id=blue"><img src="tg://photo?id=green"><img src="tg://photo?id=orange"></tg-slideshow>'
                    '<h2>Коллаж</h2><tg-collage><img src="tg://photo?id=tile1"><img src="tg://photo?id=tile2"></tg-collage>'
                    '<h2>Ещё возможности</h2><blockquote>Цитату можно использовать для главной мысли.</blockquote>'
                    '<details><summary>Нажми, чтобы раскрыть</summary><p>Этот абзац скрыт до нажатия.</p></details>'
                    '<p><b>Жирный</b>, <i>курсив</i>, <u>подчёркивание</u> и <a href="https://myberlin.online">скрытая ссылка</a>.</p>')
                names=['cover','blue','green','orange','tile1','tile2']
                rich_data={'html':rich_html,'media':[{'id':k,'media':{'type':'photo','media':'attach://'+k}} for k in names]}
                ff={k:(k+'.png',picture(i%3).getvalue(),'image/png') for i,k in enumerate(names)}
                rich=bot_call(token,'sendRichMessage',{'chat_id':str(chat['id']),'rich_message':json.dumps(rich_data,ensure_ascii=False),'disable_notification':'true'},ff)
                if rich:
                    assert rich.get('chat',{}).get('id')==chat['id'] and isinstance(rich.get('message_id'),int)
                    blocks=(rich.get('rich_message') or {}).get('blocks') or []
                    bt=[b.get('type') for b in blocks]
                    print('DEMO RICH', rich['message_id'], 'BLOCKS',bt,flush=True)
                    if not {'photo','slideshow','collage'}.issubset(set(bt)):
                        print('RICH: returned result missing one or more requested block types')
            else: print('RICH: bot has no posting permission in test channel; no permission changed.')
        else: print('RICH: Bot API test channel could not be verified.')
        # Native album is deliberately a separate example.
        if not rich:
            album=await user.send_file(peer,[picture(0),picture(1),picture(2)],caption=MARKER+' | 2\n\nОбычный альбом из трёх изображений (не Rich Message).',silent=True)
            assert len(album)==3 and len({m.grouped_id for m in album})==1 and album[0].grouped_id
            print('DEMO ALBUM',','.join(str(m.id) for m in album),flush=True)
        # Verify published button sample, not just its scheduled ID.
        deadline=asyncio.get_running_loop().time()+150
        while asyncio.get_running_loop().time()<deadline:
            history=await user.get_messages(peer,limit=20)
            found=[m for m in history if m.message==text]
            if found:
                assert len(found)==1 and found[0].via_bot_id==bot.id and found[0].photo and markup_matches(found[0],pairs,check_style=True,danger_indices=(3,))
                print('DEMO BUTTONS PUBLISHED',found[0].id,flush=True)
                return
            await asyncio.sleep(5)
        print('DEMO BUTTONS: still scheduled/unconfirmed after waiting, do not duplicate.',flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
