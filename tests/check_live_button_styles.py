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
    import uuid
    from telethon import events
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    bot=None
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        mark=MARKER+' | 8'
        assert not any(mark in (m.message or '') for m in await user.get_messages(peer,limit=60))
        me=await user.get_me()
        print('USER PREMIUM',bool(me.premium),flush=True)
        sticker=bot_call(token,'getCustomEmojiStickers',{'custom_emoji_ids':json.dumps(['5368324170671202286'])})
        assert sticker and (sticker[0].get('is_animated') or sticker[0].get('is_video'))
        eid=int(sticker[0]['custom_emoji_id'])
        body=mark+'\nАнимированный эмодзи: 👍'
        ens=[types.MessageEntityCustomEmoji(offset=body.index('👍'),length=2,document_id=eid)]
        bot=TelegramClient(StringSession(),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        assert bot_me.bot and (bot_me.username or '').lower()==name
        nonce='emoji-'+uuid.uuid4().hex
        @bot.on(events.InlineQuery)
        async def answer(event):
            if event.sender_id!=me.id or event.text!=nonce:return
            try:
                result=await event.builder.article('Animated emoji demo',id=nonce,text=body,parse_mode=None)
                result.send_message.entities=ens
                await event.answer([result],cache_time=0,private=True)
            except Exception as exc:
                print('INLINE EMOJI BUILD',type(exc).__name__,flush=True)
        try:
            res=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=await user.get_input_entity(name),peer=peer,query=nonce,offset='')),timeout=12)
            assert len(res.results)==1 and res.results[0].id==nonce
            payload=res.results[0].send_message
            assert any(isinstance(e,types.MessageEntityCustomEmoji) and e.document_id==eid for e in payload.entities or [])
            ans=await user(functions.messages.SendInlineBotResultRequest(peer=peer,query_id=res.query_id,id=nonce,random_id=int.from_bytes(os.urandom(8),'little',signed=True),silent=True))
            messages=[u.message for u in getattr(ans,'updates',[]) if isinstance(u,types.UpdateNewChannelMessage)]
            assert len(messages)==1
            msg=await user.get_messages(peer,ids=messages[0].id)
            print('DEMO INLINE EMOJI',msg.id,any(isinstance(e,types.MessageEntityCustomEmoji) for e in msg.entities or []),flush=True)
            return
        except Exception as exc:
            print('INLINE EMOJI NOT CONFIRMED',type(exc).__name__,flush=True)
            assert not any(mark in (m.message or '') for m in await user.get_messages(peer,limit=60)), 'Message already posted; no duplicate'
        if me.premium:
            msg=await user.send_message(peer,body,formatting_entities=ens,link_preview=False,silent=True)
            msg=await user.get_messages(peer,ids=msg.id)
            print('DEMO USER EMOJI',msg.id,any(isinstance(e,types.MessageEntityCustomEmoji) for e in msg.entities or []),flush=True)
        else:
            print('DIRECT USER EMOJI NOT TESTED: not premium',flush=True)
    finally:
        if bot:await bot.disconnect()
        await user.disconnect()
asyncio.run(main())
