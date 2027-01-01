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

def pdf_file():
    stream=b"BT /F1 18 Tf 50 770 Td (MYBERLIN - TEST DOCUMENT) Tj 0 -35 Td /F1 12 Tf (Example attachment inside a Telegram article.) Tj ET"
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    out=b"%PDF-1.4\n"; offsets=[0]
    for i,ob in enumerate(objs,1):
        offsets.append(len(out));out+=str(i).encode()+b" 0 obj\n"+ob+b"\nendobj\n"
    pos=len(out);out+=b"xref\n0 6\n0000000000 65535 f \n"+b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets[1:])+b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(pos).encode()+b"\n%%EOF\n"
    return out


# Verify a Rich Message can be placed in the native user queue using the existing inline bot.
# Scope: exact test channel; no edits/deletions or production queue access.
async def main():
    import uuid, inspect
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    api_id=int(os.environ['TELEGRAM_API_ID'])
    api_hash=os.environ['TELEGRAM_API_HASH']
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),api_id,api_hash)
    bot=TelegramClient(StringSession(),api_id,api_hash)
    mark='MYBERLIN NATIVE QUEUE TEST 01.01.2027'
    nonce='rich-queue-'+uuid.uuid4().hex
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        history=await user.get_messages(peer,limit=60)
        queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
        assert not any(mark in str(m) for m in [*history,*queue]), 'Test already exists'
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        assert bot_me.bot and bot_me.username.lower()==name
        me=await user.get_me()
        from telethon import events
        html='<h1>'+mark+'</h1><p>Проверка настоящей отложенной статьи.</p><hr/><details><summary>Пример</summary><p>Раскрывающийся текст.</p></details>'
        status=[]
        @bot.on(events.InlineQuery)
        async def answer(event):
            if event.sender_id!=me.id or event.text!=nonce:
                return
            result={'type':'article','id':nonce,'title':'Rich Message queue test','input_message_content':{'rich_message':{'html':html}}}
            answer_id=str(event.query.query_id & ((1<<64)-1))
            try:
                reply=await asyncio.to_thread(bot_call,token,'answerInlineQuery',{'inline_query_id':answer_id,'results':json.dumps([result],ensure_ascii=False),'cache_time':0,'is_personal':'true'})
                status.append(reply)
                print('RICH INLINE ANSWER',reply,flush=True)
            except Exception as exc:
                print('Rich answer exception',type(exc).__name__,flush=True)
        try:
            results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=await user.get_input_entity(name),peer=peer,query=nonce,offset='')),timeout=65)
            assert len(results.results)==1 and results.results[0].id==nonce, 'No matching rich inline result'
            result=results.results[0]
            print('RICH INLINE TYPE',type(result.send_message).__name__,flush=True)
            assert 'rich' in type(result.send_message).__name__.lower() or getattr(result.send_message,'rich_message',None) is not None, 'Rich result not returned as native rich content'
            target=datetime.now(timezone.utc)+timedelta(minutes=4)
            sent=await user(functions.messages.SendInlineBotResultRequest(peer=peer,query_id=results.query_id,id=nonce,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=target,silent=True))
            messages=[u.message for u in getattr(sent,'updates',[]) if isinstance(u,types.UpdateNewScheduledMessage)]
            assert len(messages)==1
            q=(await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
            stored=next(m for m in q if m.id==messages[0].id)
            assert stored.via_bot_id==bot_me.id
            assert mark in str(stored), 'Marker missing in native queue message'
            print('RICH QUEUE OK',stored.id,'schedule',stored.date.isoformat(),'media',type(stored.media).__name__,'rich',bool(getattr(stored,'rich_message',None)),flush=True)
        except Exception as exc:
            print('RICH QUEUE NOT CONFIRMED',type(exc).__name__,str(exc)[:160],flush=True)
            raise
    finally:
        await bot.disconnect()
        await user.disconnect()
asyncio.run(main())
