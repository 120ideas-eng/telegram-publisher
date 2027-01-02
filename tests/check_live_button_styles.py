"""Isolated test only: verify one native Rich Message details block scheduled via the established inline bot.
No Google Sheet or production channel access. Remove only the unique synthetic scheduled record.
"""
import asyncio, io, os, struct, sys, uuid, zlib, inspect
from datetime import datetime, timedelta, timezone
from html import escape
sys.path.insert(0,'.')
from telethon import TelegramClient, types, functions, events
from telethon.sessions import StringSession

def photo():
    def chunk(t, b):
        return struct.pack('!I', len(b)) + t + b + struct.pack('!I', zlib.crc32(t+b)&0xffffffff)
    w=h=64
    payload=b''.join(b'\0'+b'\x11\x55\x99'*w for _ in range(h))
    f=io.BytesIO(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(payload))+chunk(b'IEND',b''))
    f.name='synthetic-details-cover.png'
    return f

def plain(value):
    """Read text from nested TL rich text (TextPlain, TextConcat, TextItalic, TextUrl)."""
    if value is None: return ''
    if isinstance(value,str): return value
    if isinstance(value,(tuple,list)): return ''.join(plain(x) for x in value)
    if hasattr(value,'texts'): return plain(value.texts)
    if hasattr(value,'text'): return plain(value.text)
    return ''

def walk(value):
    if isinstance(value,(tuple,list)):
        for v in value: yield from walk(v)
    elif value is not None and hasattr(value,'to_dict'):
        yield value
        for key in ('blocks','text','texts','title','caption'):
            if hasattr(value,key):
                yield from walk(getattr(value,key))

SUMMARY='Нажми, чтобы раскрыть ответ'
ANSWER='✅ Скрытый ответ'
EXPLANATION='Объяснение и словарь'
SOURCE='§ 32b EStG'
SOURCE_URL='https://www.gesetze-im-internet.de/estg/__32b.html'
FOOTER='Подпись и ссылки остаются видны'
FOOTER_URL='https://myberlin.online/calendar'

def verify_rich(rich, marker, photo_id=None):
    assert isinstance(rich,types.RichMessage), 'Not a native RichMessage'
    blocks=rich.blocks
    assert len(blocks)>=4, 'Incomplete root blocks'
    assert isinstance(blocks[0],types.PageBlockPhoto), 'Cover not the first native photo block'
    assert any(p.id==blocks[0].photo_id for p in rich.photos), 'Embedded cover missing'
    if photo_id is not None:
        assert blocks[0].photo_id==photo_id, 'Cover ID differs'
    detail=[b for b in blocks if isinstance(b,types.PageBlockDetails)]
    assert len(detail)==1, 'Expected one native details block'
    d=detail[0]
    assert not getattr(d,'open',False), 'Details starts open'
    assert plain(d.title)==SUMMARY, 'Incorrect visible summary'
    hidden='\n'.join(plain(getattr(b,'text',None)) for b in d.blocks)
    assert ANSWER in hidden and EXPLANATION in hidden and SOURCE in hidden, 'Answer/source not in details'
    assert any(getattr(x,'url',None)==SOURCE_URL for x in walk(d)), 'Source link not preserved'
    assert any(type(x).__name__=='TextItalic' for x in walk(d)), 'German italic not preserved'
    outside=[b for b in blocks if b is not d]
    visible='\n'.join(plain(getattr(b,'text',None)) for b in outside)
    assert marker in visible and FOOTER in visible and ANSWER not in visible, 'Visible content mismatch'
    assert any(getattr(x,'url',None)==FOOTER_URL for b in outside for x in walk(b)), 'Footer link missing'
    assert not any(type(x).__name__ in ('PageBlockBlockquote','PageBlockBlockquoteBlocks','TextSpoiler') for x in walk(blocks)), 'Substitution with quote/spoiler'
    return blocks[0].photo_id

async def main():
    for name in ('InputBotInlineMessageRichMessage','InputRichMessageHTML','InputRichFilePhoto','BotInlineMessageRichMessage','RichMessage','PageBlockDetails','PageBlockPhoto'):
        cls=getattr(types,name,None)
        assert cls is not None, f'Telethon pinned dependency does not support {name}'
        print('Native type:',name,inspect.signature(cls),flush=True)
    name=os.environ['PUBLISHER_INLINE_BOT_USERNAME'].strip().lstrip('@').lower()
    assert name=='myberlin_media_bot'
    token=os.environ['PUBLISHER_INLINE_BOT_TOKEN']
    credentials=(int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),*credentials)
    bot=TelegramClient(StringSession(),*credentials)
    unique=uuid.uuid4().hex
    marker='HORIZONT SYNTHETIC DETAILS TEST '+unique
    nonce='rich-details-'+unique
    when=(datetime.now(timezone.utc)+timedelta(days=14)).replace(microsecond=0)
    channel=None
    bot_id=None
    scheduled_id=None
    submitted=False
    errors=[]
    async def exact():
        queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=channel,hash=0))).messages
        result=[]
        for m in queue:
            if m.date!=when or m.via_bot_id!=bot_id: continue
            rich=getattr(m,'rich_message',None)
            if rich is not None and any(marker==plain(getattr(b,'text',None)) for b in rich.blocks):
                result.append(m)
            elif m.message==marker:
                result.append(m)
        return result
    try:
        user.flood_sleep_threshold=0
        bot.flood_sleep_threshold=0
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity('germany_ukraina')
        assert isinstance(entity,types.Channel) and (entity.username or '').lower()=='germany_ukraina', 'Wrong test channel'
        channel=await user.get_input_entity(entity)
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        assert bot_me.bot and (bot_me.username or '').lower()==name, 'Unexpected bot'
        bot_id=bot_me.id
        me=await user.get_me()
        assert not await exact()
        html=(
          '<img src="tg://photo?id=cover">'
          f'<p>{escape(marker)}</p><p>Вопрос: как называется ответ?</p>'
          f'<details><summary>{escape(SUMMARY)}</summary><p>{escape(ANSWER)}</p>'
          f'<p>{escape(EXPLANATION)}: <i>Krankengeld</i></p><p><a href="{SOURCE_URL}">{escape(SOURCE)}</a></p></details>'
          f'<p>{escape(FOOTER)}: <a href="{FOOTER_URL}">Календарь</a></p>'
        )
        @bot.on(events.InlineQuery)
        async def handler(event):
            if event.sender_id!=me.id or event.text!=nonce: return
            try:
                result=await event.builder.photo(photo(),id=nonce,text=marker,parse_mode=None)
                file=types.InputRichFilePhoto(id='cover',photo=result.photo)
                result.send_message=types.InputBotInlineMessageRichMessage(
                    rich_message=types.InputRichMessageHTML(html=html,files=[file]))
                await event.answer([result],cache_time=0,private=True)
            except Exception as exc:
                errors.append(type(exc).__name__)
                print('INLINE BUILD/ANSWER ERROR:',type(exc).__name__,flush=True)
                # End the request without ever returning a plain fallback.
                await event.answer([],cache_time=0,private=True)
        results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(
            bot=await user.get_input_entity(name),peer=channel,query=nonce,offset='')),timeout=60)
        assert not errors, 'Inline construction failed'
        assert len(results.results)==1
        selected=results.results[0]
        assert selected.id==nonce and getattr(selected,'photo',None) is not None
        payload=selected.send_message
        assert isinstance(payload,types.BotInlineMessageRichMessage), 'Inline result not native Rich Message'
        cover_id=verify_rich(payload.rich_message,marker,selected.photo.id)
        assert not getattr(payload,'reply_markup',None)
        print('PASS: native rich inline payload; closed details, cover, title, source and footer',flush=True)
        submitted=True
        response=await user(functions.messages.SendInlineBotResultRequest(peer=channel,
            query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=when))
        updates=list(getattr(response,'updates',[]) or [])
        if getattr(response,'update',None) is not None: updates.append(response.update)
        acknowledged=[u.message for u in updates if isinstance(u,types.UpdateNewScheduledMessage)]
        assert len(acknowledged)==1, 'Missing scheduled acknowledgment'
        scheduled_id=acknowledged[0].id
        assert acknowledged[0].via_bot_id==bot_id
        verify_rich(acknowledged[0].rich_message,marker,cover_id)
        found=await exact()
        assert len(found)==1 and found[0].id==scheduled_id
        m=found[0]
        assert m.via_bot_id==bot_id and m.date==when and not m.reply_markup
        verify_rich(m.rich_message,marker,cover_id)
        print('PASS: native scheduled Rich Message Details, closed by default, full cover and links, bot attribution; no quote or spoiler',flush=True)
    finally:
        try:
            if submitted and channel is not None and user.is_connected():
                own=await exact()
                if own:
                    assert len(own)==1 and (scheduled_id is None or own[0].id==scheduled_id)
                    await user(functions.messages.DeleteScheduledMessagesRequest(peer=channel,id=[own[0].id]))
                    assert not await exact()
                    print('Verified cleanup: exactly one synthetic Details record',flush=True)
                elif scheduled_id is not None:
                    # If the server returned a scheduled ID but structure could not
                    # be inspected, do not delete anything ambiguous.
                    raise RuntimeError('Synthetic scheduled ID not independently verified; manual test-channel cleanup needed')
        finally:
            await bot.disconnect()
            await user.disconnect()

asyncio.run(main())
