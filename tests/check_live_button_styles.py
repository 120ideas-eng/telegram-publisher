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
        mark=MARKER+' | 6'
        for m in history:
            if mark in (m.message or '') or mark in str(getattr(m,'rich_message',None)):
                print('DEMO RICH EXISTING',m.id,flush=True)
                return
        try:
            p=(await user(functions.channels.GetParticipantRequest(channel=peer,participant=bot))).participant
        except UserNotParticipantError:
            p=None
        assert isinstance(p,types.ChannelParticipantAdmin), 'Existing test permission missing'
        assert isinstance(p,types.ChannelParticipantAdmin) and p.admin_rights.post_messages is True
        rights=p.admin_rights.to_dict()
        assert not any(v is True for k,v in rights.items() if k not in ('post_messages','other')), 'Unexpected existing rights; no post'
        print('TEST BOT ADMIN VERIFIED: post_messages only',flush=True)
        chat=bot_call(token,'getChat',{'chat_id':'@'+CHANNEL})
        assert chat and chat['id']==utils.get_peer_id(entity) and chat.get('username','').lower()==CHANNEL
        member=bot_call(token,'getChatMember',{'chat_id':str(chat['id']),'user_id':str(me['id'])})
        assert member and member['status']=='administrator' and member['can_post_messages']
        assert not any(v is True for k,v in member.items() if k.startswith('can_') and k not in ('can_post_messages','can_manage_chat')), 'Unexpected bot API rights'
        import tempfile, subprocess, shutil
        ffmpeg=shutil.which('ffmpeg')
        if not ffmpeg:
            subprocess.run([sys.executable,'-m','pip','install','imageio-ffmpeg==0.6.0'],check=True)
            import imageio_ffmpeg
            ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            for i in range(3): (tmp/f'{i}.png').write_bytes(picture(i).getvalue())
            subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y','-framerate','1','-i',str(tmp/'%d.png'),'-vf','fps=12,format=yuv420p','-an','-c:v','libx264','-movflags','+faststart',str(tmp/'demo.mp4')],check=True)
            subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y','-framerate','1','-i',str(tmp/'%d.png'),'-vf','scale=360:240','-loop','0',str(tmp/'demo.gif')],check=True)
            html=('<h1>'+mark+'</h1><h2>Видео внутри текста</h2><p>Короткий ролик без звука.</p>'
                '<video src="tg://video?id=clip"></video><p>Текст после видео.</p>'
                '<h2>GIF-анимация</h2><video src="tg://video?id=gif"></video><p>Текст после анимации.</p>'
                '<h2>Скрытое фото</h2><figure><img src="tg://photo?id=hidden" tg-spoiler/><figcaption>Нажми на фото, чтобы открыть его.</figcaption></figure>')
            files={'clip':('demo.mp4',(tmp/'demo.mp4').read_bytes(),'video/mp4'),'gif':('demo.gif',(tmp/'demo.gif').read_bytes(),'image/gif'),'hidden':('hidden.png',picture(0).getvalue(),'image/png')}
            rich={'html':html,'media':[{'id':k,'media':{'type':t,'media':'attach://'+k}} for k,t in [('clip','video'),('gif','animation'),('hidden','photo')]]}
            msg=bot_call(token,'sendRichMessage',{'chat_id':str(chat['id']),'rich_message':json.dumps(rich,ensure_ascii=False),'disable_notification':'true'},files)
        if not msg: raise RuntimeError('Rich message not confirmed')
        assert msg['chat']['id']==chat['id'] and msg['message_id']
        blocks=msg.get('rich_message',{}).get('blocks',[])
        print('DEMO RICH PUBLISHED',msg['message_id'],'BLOCKS',[b.get('type') for b in blocks],flush=True)
        assert blocks, 'API did not return rich blocks'
        emojiid='5368324170671202286'
        stickers=bot_call(token,'getCustomEmojiStickers',{'custom_emoji_ids':json.dumps([emojiid])})
        if stickers and (stickers[0].get('is_animated') or stickers[0].get('is_video')):
            emoji=bot_call(token,'sendMessage',{'chat_id':str(chat['id']),'text':MARKER+' | 7\nАнимированный эмодзи: <tg-emoji emoji-id="'+emojiid+'">👍</tg-emoji>','parse_mode':'HTML','disable_notification':'true'})
            if emoji:
                custom=any(e.get('type')=='custom_emoji' for e in emoji.get('entities',[]))
                print('DEMO EMOJI',emoji['message_id'],'CUSTOM',custom,flush=True)
        else:
            print('DEMO EMOJI NOT VERIFIED: source sticker not animated',flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
