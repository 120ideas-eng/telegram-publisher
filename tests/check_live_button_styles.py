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
    import uuid, inspect
    from telethon import events
    mark=MARKER+' | 3'
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    bot=None
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        history=await user.get_messages(peer,limit=50)
        existing=[m for m in history if mark in (m.message or '')]
        if len(existing)>1:raise RuntimeError('Duplicate marker; no writes')
        # Normal Telegram text features, one clearly marked sample.
        parts=[(mark,None),('Форматирование Telegram',types.MessageEntityBold),
               ('Жирный заголовок',types.MessageEntityBold),('Курсив для акцента',types.MessageEntityItalic),
               ('Подчёркнутый текст',types.MessageEntityUnderline),('Перечёркнутый текст',types.MessageEntityStrike),
               ('Нажми на скрытый текст: секрет открыт!',None),
               ('Обычная цитата: выделяем главное.',types.MessageEntityBlockquote),
               ('Раскрывающаяся цитата: можно спрятать длинное пояснение.\nВторая строка подробностей.\nТретья строка.\nЧетвёртая строка.\nПятая строка.',None),
               ('Перейти на myBERLIN.online',None)]
        body='\n\n'.join(x[0] for x in parts)
        ens=[]
        for t,cls in parts:
            if cls:
                ens.append(cls(offset=body.index(t),length=len(t)))
        hidden='секрет открыт!'
        ens.append(types.MessageEntitySpoiler(body.index(hidden),len(hidden)))
        expandable=parts[-2][0]
        if 'collapsed' in inspect.signature(types.MessageEntityBlockquote).parameters:
            ens.append(types.MessageEntityBlockquote(offset=body.index(expandable),length=len(expandable),collapsed=True))
        else:
            ens.append(types.MessageEntityBlockquote(offset=body.index(expandable),length=len(expandable)))
        link=parts[-1][0]
        ens.append(types.MessageEntityTextUrl(body.index(link),len(link),BASE))
        msg=existing[0] if existing else await user.send_message(peer,body,formatting_entities=ens,link_preview=False,silent=True)
        check=await user.get_messages(peer,ids=msg.id)
        assert check and check.message==body
        print('DEMO FORMAT',check.id,[(type(e).__name__,getattr(e,'collapsed',None)) for e in check.entities or []],flush=True)
        if sig(check.entities)!=sig(ens):print('FORMAT NORMALIZED',sig(check.entities),flush=True)
        # Native poll. Not a real survey; no attendee information.
        try:
            q='MYBERLIN DEMO | Какой формат удобнее?'
            if any(getattr(getattr(m.media,'poll',None),'question',None) and getattr(m.media.poll.question,'text',m.media.poll.question)==q for m in history):raise RuntimeError('Poll already present')
            def to_text(t):
                return types.TextWithEntities(text=t,entities=[])
            opts=[types.PollAnswer(text=to_text(v),option=bytes([i])) for i,v in enumerate(['Короткие новости','Подробные обзоры','Фото и видео'])]
            poll=types.Poll(id=0,question=to_text(q),answers=opts,hash=0)
            pp=await user.send_message(peer,file=types.InputMediaPoll(poll=poll),silent=True)
            assert (await user.get_messages(peer,ids=pp.id)).media.poll
            print('DEMO POLL',pp.id,flush=True)
        except Exception as exc:
            print('POLL NOT CONFIRMED:',type(exc).__name__,str(exc)[:160],flush=True)
            print('POLL SIGNATURES',inspect.signature(types.Poll),inspect.signature(types.PollAnswer),inspect.signature(types.InputMediaPoll),flush=True)
        # Attempt a true Rich Message by inline answer, no admin permission change.
        bot=TelegramClient(StringSession(),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        assert bot_me.bot and (bot_me.username or '').lower()==name
        me=await user.get_me()
        nonce='rich-'+uuid.uuid4().hex
        outcome=asyncio.Event()
        @bot.on(events.InlineQuery)
        async def answer(event):
            if event.sender_id!=me.id or event.text!=nonce:return
            try:
                # The builder uploads to Telegram without sending a visible message.
                fids=[]
                for i in range(3):
                    uploaded=await bot.upload_file(picture(i))
                    media=await bot(functions.messages.UploadMediaRequest(peer=types.InputPeerSelf(),media=types.InputMediaUploadedPhoto(file=uploaded)))
                    encoded=utils.pack_bot_file_id(media.photo)
                    assert isinstance(encoded,str) and encoded, 'No usable Bot API photo file ID'
                    fids.append(encoded)
                rich_html=('<h1>MYBERLIN DEMO 01.01.2027 | 4</h1><p>Фото между абзацами:</p>'
                    '<img src="tg://photo?id=blue"><p>Текст продолжается после изображения.</p>'
                    '<h2>Карусель</h2><tg-slideshow><img src="tg://photo?id=blue"><img src="tg://photo?id=green"><img src="tg://photo?id=orange"></tg-slideshow>'
                    '<h2>Коллаж</h2><tg-collage><img src="tg://photo?id=green"><img src="tg://photo?id=orange"></tg-collage>'
                    '<blockquote>Цитата для главной мысли.</blockquote><details><summary>Нажми, чтобы раскрыть</summary><p>Подробности видны после нажатия.</p></details>')
                rich_data={'html':rich_html,'media':[{'id':k,'media':{'type':'photo','media':v}} for k,v in zip(['blue','green','orange'],fids)]}
                result={'type':'article','id':nonce,'title':'Rich Message: демонстрация','input_message_content':{'rich_message':rich_data}}
                qid=getattr(event.query,'query_id',None)
                if qid is None: raise RuntimeError('No inline query ID')
                ok=await asyncio.to_thread(bot_call,token,'answerInlineQuery',{'inline_query_id':str(qid),'results':json.dumps([result],ensure_ascii=False),'cache_time':'0','is_personal':'true'})
                print('RICH INLINE ANSWER',bool(ok),flush=True)
            except Exception as exc:
                print('RICH INLINE BUILD:',type(exc).__name__,flush=True)
            finally:outcome.set()
        try:
            results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=await user.get_input_entity(name),peer=peer,query=nonce,offset='')),timeout=50)
            assert len(results.results)==1 and results.results[0].id==nonce
            payload=results.results[0].send_message
            # Refuse to send unexpected fallback output.
            assert 'rich' in type(payload).__name__.lower() or getattr(payload,'rich_message',None) is not None
            response=await user(functions.messages.SendInlineBotResultRequest(peer=peer,query_id=results.query_id,id=nonce,random_id=int.from_bytes(os.urandom(8),'little',signed=True),silent=True))
            updates=list(getattr(response,'updates',[]) or [])
            messages=[u.message for u in updates if isinstance(u,types.UpdateNewChannelMessage)]
            assert len(messages)==1
            print('DEMO RICH INLINE PUBLISHED',messages[0].id,flush=True)
        except Exception as exc:
            print('RICH INLINE NOT CONFIRMED:',type(exc).__name__,flush=True)
    finally:
        if bot:await bot.disconnect()
        await user.disconnect()
asyncio.run(main())
