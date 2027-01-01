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
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        mark=MARKER+' | 10'
        assert not any(mark in (m.message or '') for m in await user.get_messages(peer,limit=60))
        url=BASE
        for label,flags in [('A – большая карточка над текстом',{'prefer_large_media':True,'show_above_text':True}),('B – компактная карточка под текстом',{'prefer_small_media':True,'show_above_text':False})]:
            body=mark+' '+label+'\n\n🌐 Берлин на ладони.\n<a href="'+url+'">Открыть myBERLIN.online</a>'
            options={'url':url,**flags}
            result=bot_call(token,'sendMessage',{'chat_id':'@'+CHANNEL,'text':body,'parse_mode':'HTML','link_preview_options':json.dumps(options),'disable_notification':'true'})
            assert result
            msg=await user.get_messages(peer,ids=result['message_id'])
            for i in range(5):
                if isinstance(msg.media,types.MessageMediaWebPage) and isinstance(msg.media.webpage,types.WebPage):break
                await asyncio.sleep(2)
                msg=await user.get_messages(peer,ids=result['message_id'])
            print('DEMO PREVIEW',label[0],msg.id,'media',type(msg.media).__name__,'webpage',type(getattr(msg.media,'webpage',None)).__name__,'above',bool(msg.invert_media),'large',bool(getattr(msg.media,'force_large_media',False)),'small',bool(getattr(msg.media,'force_small_media',False)),'photo',bool(getattr(getattr(msg.media,'webpage',None),'photo',None)),flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
