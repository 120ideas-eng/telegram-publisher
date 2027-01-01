"""One unique synthetic scheduled test, only in the previously authorized test channel."""
import asyncio, io, os, struct, sys, uuid, zlib, inspect
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
from telethon import TelegramClient, Button, types, functions
from telethon.sessions import StringSession
from inline_buttons import styled_markup, markup_matches, send_inline_photo, bot_settings


def photo():
    def chunk(t, b):
        return struct.pack('!I', len(b)) + t + b + struct.pack('!I', zlib.crc32(t+b)&0xffffffff)
    width=height=64
    payload=b''.join(b'\0'+b'\x11\x55\x99'*width for _ in range(height))
    f=io.BytesIO(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(payload))+chunk(b'IEND',b'')); f.name='synthetic.png'; return f


def sig(entities):
    result = sorted((type(e).__name__,e.offset,e.length,getattr(e,'url','')) for e in entities or [])
    print('SYNTHETIC ENTITY SIGNATURE:',result)
    return result


async def main():
    pairs=(('Site','https://myberlin.online'),('Calendar','https://myberlin.online/calendar'),('Channel','https://t.me/myBerlin_online'),('Synthetic warning','https://myberlin.online'))
    warning=(3,)
    # Inspect the real dependency; fail before any Telegram write if unsupported.
    raw=Button.url('Check','https://myberlin.online')
    print('Button class:',type(raw).__name__, 'signature:',inspect.signature(type(raw)), 'style class:',getattr(types,'KeyboardButtonStyle',None))
    markup=styled_markup(pairs,danger_indices=warning)
    assert markup_matches(type('M',(),{'reply_markup':markup})(),pairs,check_style=True,danger_indices=warning)
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    prefix='HORIZONT SYNTHETIC BUTTON TEST '+uuid.uuid4().hex+'\n'
    head='Проверка фото, текста и четырёх кнопок.'
    tail='Подробнее'
    marker=prefix+head+'\n'+tail
    when=(datetime.now(timezone.utc)+timedelta(days=14)).replace(microsecond=0)
    target=None
    async def exact():
        queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=target,hash=0))).messages
        return [m for m in queue if m.message==marker and m.date==when]
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity('germany_ukraina')
        assert isinstance(entity,types.Channel) and (entity.username or '').lower()=='germany_ukraina'
        target=await user.get_input_entity(entity)
        bot=await user.get_entity(name)
        entities=[types.MessageEntityBold(len(prefix),len(head)),types.MessageEntityTextUrl(len(prefix+head+'\n'),len(tail),'https://myberlin.online/berlin-life')]
        assert not await exact()
        msg=await send_inline_photo(user,target,marker,photo(),when,entities,pairs,lambda:True,sig,danger_indices=warning)
        found=await exact()
        assert len(found)==1 and found[0].id==msg.id
        m=found[0]
        assert m.via_bot_id==bot.id and m.photo.id==msg.photo.id and sig(m.entities)==sig(entities)
        assert markup_matches(m,pairs,check_style=True,danger_indices=warning)
        print('PASS: native blue, green, default and red; 4 full-width buttons, photo, entities, native scheduling and bot identity')
    finally:
        try:
            if target is not None and user.is_connected():
                own=await exact()
                if own:
                    await user(functions.messages.DeleteScheduledMessagesRequest(peer=target,id=[m.id for m in own]))
                    assert not await exact()
                    print('Verified cleanup:',len(own),'synthetic records only')
        finally:
            await user.disconnect()

asyncio.run(main())
