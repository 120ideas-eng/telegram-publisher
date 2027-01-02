import asyncio, io, os, struct, sys, uuid, zlib, json
from datetime import datetime, timedelta, timezone
from dataclasses import replace
sys.path.insert(0,'.')
from telethon import TelegramClient, types, functions, events
from telethon.sessions import StringSession
from rich_text import entity_specs
from inline_buttons import bot_settings
"""Native Rich Message Details: approved quiz rendering and verification, isolated candidate.

This module does not publish on import. Integration must explicitly route approved
quiz rows to this path and verify the schedule before changing any old record.
"""
import re
from collections import Counter
from dataclasses import dataclass
from html import escape

SUMMARY = "Нажми, чтобы раскрыть ответ"
COVER_ID = "cover"
FOOTER = re.compile(r"\n{2,}(?:📊|🧮) @Налоги_de\b")
MARKER = re.compile(r"(?m)^"+re.escape(SUMMARY)+r":?\n")

def norm(text):
    return re.sub(r"\s+", " ", text).strip()

def utf16(text):
    return len(text.encode("utf-16-le")) // 2

def slice16(raw, start, end):
    return raw[2*start:2*end].decode("utf-16-le")

@dataclass(frozen=True)
class DetailsPayload:
    html: str
    question: str
    answer: str
    footer: str
    links: tuple
    italics: tuple

def _format_segment(src, specs, lo, hi):
    bounds=sorted({lo,hi}|{n for _,i,l,_ in specs for n in (i,i+l) if lo<n<hi})
    tags={"bold":"b","italic":"i","underline":"u","strike":"s"}
    parts=[]
    for a,b in zip(bounds,bounds[1:]):
        if a==b: continue
        chunk=escape(slice16(src,a,b)).replace("\n","<br>")
        active=[(k,u) for k,i,l,u in specs if i<=a and b<=i+l]
        for kind in ("bold","italic","underline","strike"):
            if any(k==kind for k,_ in active):
                t=tags[kind]; chunk=f"<{t}>{chunk}</{t}>"
        links={u for k,u in active if k=="link"}
        if len(links)>1: raise ValueError("Overlapping quiz hyperlinks")
        if links:
            chunk=f'<a href="{escape(next(iter(links)),quote=True)}">{chunk}</a>'
        parts.append(chunk)
    return "".join(parts)

def _paragraphs(text, specs, start, end):
    raw=text.encode("utf-16-le")
    section=text[start:end]
    base=utf16(text[:start])
    pieces=[]
    n=0
    for m in re.finditer(r"\n{2,}",section):
        chunk=section[n:m.start()]
        if chunk.strip():
            lo=base+utf16(section[:n]); hi=lo+utf16(chunk)
            pieces.append("<p>"+_format_segment(raw,specs,lo,hi)+"</p>")
        n=m.end()
    chunk=section[n:]
    if chunk.strip():
        lo=base+utf16(section[:n]); hi=lo+utf16(chunk)
        pieces.append("<p>"+_format_segment(raw,specs,lo,hi)+"</p>")
    return "".join(pieces)

def build_payload(text, specs):
    marks=list(MARKER.finditer(text))
    if len(marks)!=1: raise ValueError("Missing or repeated quiz Details marker")
    m=marks[0]
    f=FOOTER.search(text,m.end())
    if not f: raise ValueError("Quiz must have a separate signature")
    question=text[:m.start()].strip()
    answer=text[m.end():f.start()].strip()
    footer_start=f.start()
    while text[footer_start]=="\n": footer_start+=1
    footer=text[footer_start:].strip()
    if not question or not answer or not footer: raise ValueError("Incomplete quiz")
    result='<img src="tg://photo?id=cover">'+_paragraphs(text,specs,0,m.start())
    result+=f"<details><summary>{escape(SUMMARY)}</summary>"+_paragraphs(text,specs,m.end(),f.start())+"</details>"
    result+=_paragraphs(text,specs,footer_start,len(text))
    raw=text.encode("utf-16-le")
    links=tuple((norm(slice16(raw,i,i+l)),u) for k,i,l,u in specs if k=="link")
    italic=tuple(norm(slice16(raw,i,i+l)) for k,i,l,u in specs if k=="italic")
    return DetailsPayload(result,question,answer,footer,links,italic)

def plain(value):
    if value is None: return ""
    if isinstance(value,str): return value
    if isinstance(value,(tuple,list)): return "".join(plain(x) for x in value)
    if hasattr(value,"texts"): return plain(value.texts)
    if hasattr(value,"text"): return plain(value.text)
    return ""

def walk(value):
    if isinstance(value,(tuple,list)):
        for v in value: yield from walk(v)
    elif value is not None and hasattr(value,"to_dict"):
        yield value
        for key in ("blocks","text","texts","title","caption"):
            if hasattr(value,key): yield from walk(getattr(value,key))

def _block_text(blocks):
    return norm("\n".join(plain(getattr(b,"text",None)) for b in blocks))

def verify_rich(rich,payload,photo_id=None):
    """Verify native structure and actual words/links/italics, not just an API OK."""
    if type(rich).__name__!="RichMessage": return False
    blocks=list(rich.blocks)
    if len(blocks)<4 or type(blocks[0]).__name__!="PageBlockPhoto": return False
    cover=blocks[0].photo_id
    if photo_id is not None and cover!=photo_id: return False
    if not any(x.id==cover for x in rich.photos): return False
    ds=[i for i,b in enumerate(blocks) if type(b).__name__=="PageBlockDetails"]
    if len(ds)!=1: return False
    i=ds[0]; d=blocks[i]
    if getattr(d,"open",False) or plain(d.title)!=SUMMARY: return False
    if _block_text(blocks[1:i])!=norm(payload.question): return False
    if _block_text(d.blocks)!=norm(payload.answer): return False
    if _block_text(blocks[i+1:])!=norm(payload.footer): return False
    nodes=list(walk(blocks))
    if any(type(x).__name__ in ("PageBlockBlockquote","PageBlockBlockquoteBlocks","TextSpoiler") for x in nodes):
        return False
    links=Counter((norm(plain(x)),x.url) for x in nodes if type(x).__name__=="TextUrl")
    if links!=Counter(payload.links): return False
    italics=Counter(norm(plain(x)) for x in nodes if type(x).__name__=="TextItalic")
    if italics!=Counter(payload.italics): return False
    return True

async def send_inline_details(user,channel,payload,photo,target,validate,*,bot_settings):
    """Native inline Rich Message. No fallback to caption, spoiler or block quote."""
    import asyncio,os,uuid
    from telethon import TelegramClient,events,functions,types
    from telethon.sessions import StringSession
    token,name=bot_settings()
    bot=TelegramClient(StringSession(),int(os.environ["TELEGRAM_API_ID"]),os.environ["TELEGRAM_API_HASH"])
    nonce="details-"+uuid.uuid4().hex
    errors=[]
    try:
        bot.flood_sleep_threshold=0
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        if not bot_me.bot or (bot_me.username or "").lower()!=name:
            raise RuntimeError("Details bot identity mismatch")
        me=await user.get_me()
        @bot.on(events.InlineQuery)
        async def handler(event):
            if event.sender_id!=me.id or event.text!=nonce:return
            try:
                photo.seek(0)
                result=await event.builder.photo(photo,id=nonce,text=SUMMARY,parse_mode=None)
                file=types.InputRichFilePhoto(id=COVER_ID,photo=result.photo)
                result.send_message=types.InputBotInlineMessageRichMessage(
                    rich_message=types.InputRichMessageHTML(html=payload.html,files=[file]))
                await event.answer([result],cache_time=0,private=True)
            except Exception as exc:
                errors.append(type(exc).__name__)
                await event.answer([],cache_time=0,private=True)
        results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(
            bot=await user.get_input_entity(name),peer=channel,query=nonce,offset="")),timeout=60)
        if errors or len(results.results)!=1: raise RuntimeError("Rich inline response missing")
        selected=results.results[0]
        if selected.id!=nonce or not getattr(selected,"photo",None):raise RuntimeError("Rich cover missing")
        content=selected.send_message
        if not isinstance(content,types.BotInlineMessageRichMessage) or content.reply_markup:
            raise RuntimeError("Rich inline content absent or unexpected buttons")
        if not verify_rich(content.rich_message,payload,selected.photo.id):
            raise RuntimeError("Rich inline payload differs; no send")
        if not validate():raise RuntimeError("Row/format/time changed before rich inline send")
        response=await user(functions.messages.SendInlineBotResultRequest(peer=channel,
            query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),"little",signed=True),
            schedule_date=target))
        updates=list(getattr(response,"updates",[]) or [])
        if getattr(response,"update",None) is not None:updates.append(response.update)
        ack=[u.message for u in updates if isinstance(u,types.UpdateNewScheduledMessage)]
        if len(ack)!=1:raise RuntimeError("Rich scheduled acknowledgment missing")
        msg=ack[0]
        if msg.via_bot_id!=bot_me.id or msg.reply_markup or msg.date!=target or not verify_rich(msg.rich_message,payload,selected.photo.id):
            raise RuntimeError("Rich scheduled acknowledgment differs")
        found=[m for m in (await user(functions.messages.GetScheduledHistoryRequest(peer=channel,hash=0))).messages if m.id==msg.id]
        if len(found)!=1 or found[0].via_bot_id!=bot_me.id or found[0].date!=target or found[0].reply_markup or not verify_rich(found[0].rich_message,payload,selected.photo.id):
            raise RuntimeError("Rich scheduled queue not independently confirmed")
        return msg
    finally:
        await bot.disconnect()

def test_photo():
    def chunk(t, b):
        return struct.pack('!I', len(b)) + t + b + struct.pack('!I', zlib.crc32(t+b)&0xffffffff)
    w=h=64
    payload=b''.join(b'\0'+b'\x11\x55\x99'*w for _ in range(h))
    f=io.BytesIO(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(payload))+chunk(b'IEND',b''))
    f.name='synthetic-details-cover.png'
    return f
CELL=json.loads("{\"formattedValue\":\"В 2026 году Марина работала по трудовому договору и получала зарплату. Во время болезни она также получила 900 € Krankengeld от медицинской страховой кассы. Обязана ли она подавать налоговую декларацию за 2026 год?\\n\\n\\nНет, Krankengeld не облагается налогом.\\nДа, поскольку Krankengeld превышает 410 €.\\nНет, если работодателем уже удержан налог.\\n\\n\\nНажми, чтобы раскрыть ответ:\\n✅ Да, поскольку Krankengeld превышает 410 €.\\nKrankengeld не облагается налогом, но учитывается при определении налоговой ставки. При получении таких выплат свыше 410 € за год возникает обязанность подать декларацию.\\n\\n\\nKrankengeld – пособие по болезни\\nProgressionsvorbehalt – учёт необлагаемых доходов при расчёте налоговой ставки\\n§ 32b EStG\\n§ 46 EStG\\n\\n\\n🧮 @Налоги_de\\n🧮 @Бухгалтерия_de\\n🧮 @Теперь я живу в Берлине\\n\\nБерлин на ладони\\nwww.myBERLIN.online\\nКалендарь мероприятий\",\"userEnteredValue\":{\"stringValue\":\"В 2026 году Марина работала по трудовому договору и получала зарплату. Во время болезни она также получила 900 € Krankengeld от медицинской страховой кассы. Обязана ли она подавать налоговую декларацию за 2026 год?\\n\\n\\nНет, Krankengeld не облагается налогом.\\nДа, поскольку Krankengeld превышает 410 €.\\nНет, если работодателем уже удержан налог.\\n\\n\\nНажми, чтобы раскрыть ответ:\\n✅ Да, поскольку Krankengeld превышает 410 €.\\nKrankengeld не облагается налогом, но учитывается при определении налоговой ставки. При получении таких выплат свыше 410 € за год возникает обязанность подать декларацию.\\n\\n\\nKrankengeld – пособие по болезни\\nProgressionsvorbehalt – учёт необлагаемых доходов при расчёте налоговой ставки\\n§ 32b EStG\\n§ 46 EStG\\n\\n\\n🧮 @Налоги_de\\n🧮 @Бухгалтерия_de\\n🧮 @Теперь я живу в Берлине\\n\\nБерлин на ладони\\nwww.myBERLIN.online\\nКалендарь мероприятий\"},\"effectiveFormat\":{\"textFormat\":{\"fontFamily\":\"Arial\",\"fontSize\":10,\"bold\":false,\"italic\":false,\"strikethrough\":false,\"underline\":false}},\"textFormatRuns\":[{},{\"startIndex\":113,\"format\":{\"italic\":true}},{\"startIndex\":124},{\"startIndex\":222,\"format\":{\"italic\":true}},{\"startIndex\":233},{\"startIndex\":271,\"format\":{\"italic\":true}},{\"startIndex\":282},{\"startIndex\":390,\"format\":{\"italic\":true}},{\"startIndex\":401},{\"startIndex\":419,\"format\":{\"italic\":true}},{\"startIndex\":430},{\"startIndex\":592,\"format\":{\"italic\":true}},{\"startIndex\":603},{\"startIndex\":625,\"format\":{\"italic\":true}},{\"startIndex\":646},{\"startIndex\":704,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://www.gesetze-im-internet.de/estg/__32b.html\"}}},{\"startIndex\":714},{\"startIndex\":715,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://www.gesetze-im-internet.de/estg/__46.html\"}}},{\"startIndex\":724},{\"startIndex\":730,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://t.me/nalogi_de/410\"}}},{\"startIndex\":740},{\"startIndex\":744,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://t.me/saldo_de/416\"}}},{\"startIndex\":759},{\"startIndex\":763,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://t.me/myberlin_online/3323\"}}},{\"startIndex\":787},{\"startIndex\":789,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://t.me/addlist/4sQ3tP6F_5pkNDUy\"}}},{\"startIndex\":805},{\"startIndex\":806,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://myberlin.online/geld/aufbewahrungsfristen-dokumente\"}}},{\"startIndex\":825},{\"startIndex\":826,\"format\":{\"foregroundColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8},\"underline\":true,\"foregroundColorStyle\":{\"rgbColor\":{\"red\":0.06666667,\"green\":0.33333334,\"blue\":0.8}},\"link\":{\"uri\":\"https://myberlin.online/calendar\"}}}]}")

async def main():
    name=bot_settings()[1]
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    marker='HORIZONT SYNTHETIC DETAILS ACTUAL BODY '+uuid.uuid4().hex
    when=(datetime.now(timezone.utc)+timedelta(days=14)).replace(microsecond=0)
    channel=None
    bot_id=None
    submitted=False
    actual=build_payload(CELL['formattedValue'],entity_specs(CELL,CELL['formattedValue']))
    payload=replace(actual,html=actual.html.replace('<img src="tg://photo?id=cover">',f'<img src="tg://photo?id=cover"><p>{marker}</p>',1),question=marker+'\n\n'+actual.question)
    original_verify=globals()['verify_rich']
    def wrapped_verify(rich,p,photo_id=None):
        answer=original_verify(rich,p,photo_id)
        if not answer and rich:
            print('DIAG types:',[type(b).__name__ for b in rich.blocks],flush=True)
            ds=[i for i,b in enumerate(rich.blocks) if type(b).__name__=='PageBlockDetails']
            if len(ds)==1:
                i=ds[0];d=rich.blocks[i]
                print('DIAG text:', _block_text(rich.blocks[1:i])==norm(p.question), _block_text(d.blocks)==norm(p.answer), _block_text(rich.blocks[i+1:])==norm(p.footer),flush=True)
                nodes=list(walk(rich.blocks))
                links=Counter((norm(plain(x)),x.url) for x in nodes if type(x).__name__=='TextUrl')
                italics=Counter(norm(plain(x)) for x in nodes if type(x).__name__=='TextItalic')
                print('DIAG links count:',sum(links.values()),len(p.links),'same',links==Counter(p.links),'italic counts:',sum(italics.values()),len(p.italics),'same',italics==Counter(p.italics),flush=True)
                # Educational text and labels only, no credentials.
                if italics!=Counter(p.italics): print('DIAG italic only difference:',list((italics-Counter(p.italics)).items()),list((Counter(p.italics)-italics).items()),flush=True)
        return answer
    globals()['verify_rich']=wrapped_verify
    async def exact():
        queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=channel,hash=0))).messages
        return [m for m in queue if m.date==when and m.via_bot_id==bot_id and getattr(m,'rich_message',None) and any(marker==plain(getattr(b,'text',None)) for b in m.rich_message.blocks)]
    try:
        user.flood_sleep_threshold=0
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity('germany_ukraina')
        assert isinstance(entity,types.Channel) and (entity.username or '').lower()=='germany_ukraina'
        channel=await user.get_input_entity(entity)
        bot=await user.get_entity(name);bot_id=bot.id
        assert not await exact()
        submitted=True
        msg=await send_inline_details(user,channel,payload,test_photo(),when,lambda:True,bot_settings=bot_settings)
        own=await exact()
        assert len(own)==1 and own[0].id==msg.id
        assert verify_rich(own[0].rich_message,payload)
        print('PASS: exact approved ID 42 educational body preserved in actual native schedule incl all links and italics; synthetic cover, closed Details and bot',flush=True)
    finally:
        try:
            if submitted and channel is not None and user.is_connected():
                own=await exact()
                if own:
                    assert len(own)==1
                    await user(functions.messages.DeleteScheduledMessagesRequest(peer=channel,id=[own[0].id]))
                    assert not await exact()
                    print('Verified cleanup:',len(own),'synthetic details records',flush=True)
        finally:await user.disconnect()

asyncio.run(main())
