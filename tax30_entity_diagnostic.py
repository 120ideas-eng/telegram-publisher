import asyncio, hashlib, io, os, json, time, uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from gspread.exceptions import APIError
from google.oauth2.service_account import Credentials
from telethon import TelegramClient, Button, events, functions, types
from telethon.sessions import StringSession
from inline_buttons import markup_matches, bot_settings, url_sig
from publisher_safety import parse_schedule
from photo_drive import find_photo_by_url

EXPECTED=[{"n":30,"row":["30","22.01.2027","05:20:00","🐕 Собака помогает в работе: что можно списать?\n\nНеделя животных. Часть 5 из 7.\n\nВ Германии расходы на собаку могут стать профессиональными расходами, если животное действительно используется в работе.\n\nФедеральный финансовый суд признал затраты на служебную собаку полицейского полностью. В случае школьной собаки, которая регулярно работает с детьми, суд допустил учёт до 50% расходов на содержание. Специальное обучение для работы может учитываться полностью.\n\nНо просто взять домашнего любимца в офис недостаточно. Профессиональную связь необходимо подтвердить, а расходы, возмещённые работодателем, вычесть.\n\nWerbungskosten – профессиональные расходы.\n\nИсточники: BFH VI R 45/09 | BFH VI R 52/18\n\nСохраните себе 🐾\n\n#налоги #собаки\n#Steuern #Werbungskosten\n\n🐶 @Налоги_de\n🐶 @Бухгалтерия_de\n🐶 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","nalogi_de","Запланировано","459","","https://drive.google.com/file/d/17JL6XL8V4AOvLIVsiJZHEgpJK9WZJlOS/view","","","","",""],"pairs":[["Учёт расходов для ИП","https://myberlin.online/selbstndigkeit/buchfuhrung"],["Полистать канал о бухгалтерии","https://t.me/saldo_de/434"]]}]
TZ=ZoneInfo('Europe/Berlin')
def two_rows_match(obj,pairs):
    rows=getattr(getattr(obj,'reply_markup',None),'rows',None) or []
    if len(rows)!=2:return False
    for row,(label,url) in zip(rows,pairs):
        if len(row.buttons)!=1:return False
        b=row.buttons[0]
        if getattr(b,'text',None)!=label or url_sig(getattr(b,'url',None) or getattr(getattr(b,'type',None),'url',None))!=url_sig(url):return False
    return True
def sig(es): return sorted(bytes(e) for e in es or [])
def digest(b): return hashlib.sha256(b).hexdigest()
def safe_time(d): return (d-datetime.now(TZ)).total_seconds()>7200
def verify_row(sheet,n,expected): return (sheet.row_values(n)+['']*14)[:14]==expected
def positive_delete_ack(res,id):
    u=list(getattr(res,'updates',[]) or [])
    if getattr(res,'update',None) is not None: u.append(res.update)
    a=[x for x in u if isinstance(x,types.UpdateDeleteScheduledMessages) and id in x.messages]
    return len(a)==1 and not getattr(a[0],'sent_messages',None)
class LimitedHTTPClient(gspread.HTTPClient):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._last_request_at=0.0
    def request(self,*args,**kwargs):
        for attempt in range(5):
            delay=1.6-(time.monotonic()-self._last_request_at)
            if delay>0: time.sleep(delay)
            self._last_request_at=time.monotonic()
            try: return super().request(*args,**kwargs)
            except APIError as exc:
                status=getattr(getattr(exc,'response',None),'status_code',None)
                if status!=429 or attempt==4: raise
                time.sleep(min(2**(attempt+1),30))
async def main():
    api_id=int(os.environ['TELEGRAM_API_ID'])
    api_hash=os.environ['TELEGRAM_API_HASH']
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),api_id,api_hash)
    inlinebot=TelegramClient(StringSession(),api_id,api_hash)
    pending=None
    successes=[]
    failed=[]
    try:
        assert len(EXPECTED)>0 and len({(r['row'][4],r['row'][0]) for r in EXPECTED})==len(EXPECTED)
        assert len({(r['row'][4],r['row'][6]) for r in EXPECTED})==len(EXPECTED)
        assert all(r['row'][4] in ('saldo_de','nalogi_de') for r in EXPECTED)
        await user.connect()
        user.flood_sleep_threshold=0
        assert await user.is_user_authorized(), 'user session unauthorized'
        targets={}
        for channel in ('saldo_de','nalogi_de'):
            dest=await user.get_entity(channel)
            assert isinstance(dest,types.Channel) and (dest.username or '').lower()==channel,'wrong channel'
            rights=await user.get_permissions(dest,'me')
            assert rights.is_creator or (rights.is_admin and getattr(rights.participant.admin_rights,'post_messages',False)), 'no rights'
            targets[channel]=await user.get_input_entity(dest)
        token,name=bot_settings()
        inlinebot.flood_sleep_threshold=0
        await inlinebot.start(bot_token=token)
        bot=await inlinebot.get_me()
        assert bot.bot and (bot.username or '').lower()==name=='myberlin_media_bot','wrong bot'
        bot_entity=await user.get_input_entity(name)
        me=await user.get_me()
        credentials=Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
        workbook=gspread.authorize(credentials,http_client=LimitedHTTPClient).open_by_key('1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo')
        sheets={'saldo_de':workbook.get_worksheet_by_id(840004),'nalogi_de':workbook.get_worksheet_by_id(840003)}
        assert sheets['saldo_de'].title=='4. Бухгалтерия' and sheets['nalogi_de'].title=='3. Налоги'
        assert all(sheet.row_values(1)[10:14]==['Текст кнопки','Ссылка кнопки','Текст кнопки 2','Ссылка кнопки 2'] for sheet in sheets.values())
        chan=None
        async def queue():
            res=await user(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))
            assert hasattr(res,'messages'),'queue unavailable'
            return res.messages
        @inlinebot.on(events.InlineQuery)
        async def answer(event):
            p=pending
            if p is None or event.sender_id!=me.id or event.text!=p['nonce']: return
            p['photo'].seek(0)
            result=await event.builder.photo(p['photo'],id=p['nonce'],text=p['text'],parse_mode=None,buttons=[[Button.url(a,b)] for a,b in p['pairs']])
            result.send_message.entities=list(p['entities'])
            await event.answer([result],cache_time=0,private=True)
        for rec in EXPECTED:
            n,row,pairs=rec['n'],rec['row'],tuple(tuple(p) for p in rec['pairs'])
            chan=targets[row[4]]
            sheet=sheets[row[4]]
            old_pairs=((row[10],row[11]),(row[12],row[13]))
            postid=row[4]+':'+row[0]
            old_id=int(row[6])
            d=parse_schedule(row[1],row[2],TZ)
            new_id=None
            new_photo_id=None
            old_photo_id=None
            old_sig=None
            old_bytes=None
            send_attempted=False
            deletion_attempted=False
            try:
                assert row[5]=='Запланировано' and row[6] and ((all(row[10:14]) and pairs==old_pairs) or (not any(row[10:14]) and row[4]=='nalogi_de')), 'not approved scheduled source'
                assert len(pairs)==2 and safe_time(d),'invalid buttons or date too close'
                assert len(row[3].encode('utf-16-le'))//2<=1024,'caption too long'
                assert verify_row(sheet,n,row),'sheet row changed, stop this row'
                async def oldmatches(q):
                    a=[m for m in q if m.id==old_id]
                    return len(a)==1 and a[0].date==d and a[0].message==row[3] and bool(a[0].photo) and (old_photo_id is None or a[0].photo.id==old_photo_id) and (old_sig is None or sig(a[0].entities)==old_sig) and ((a[0].via_bot_id==bot.id and markup_matches(a[0],old_pairs)) if all(row[10:14]) else not a[0].reply_markup)
                def sameposts(q): return [m for m in q if m.message==row[3] and m.date==d]
                async def newverify(m):
                    if m.id!=new_id or m.message!=row[3] or m.date!=d or not m.photo or m.photo.id!=new_photo_id or m.via_bot_id!=bot.id or sig(m.entities)!=old_sig or not two_rows_match(m,pairs): return False
                    b=await user.download_media(m,bytes)
                    return isinstance(b,bytes) and digest(b)==digest(old_bytes)
                q=await queue()
                assert await oldmatches(q) and len(sameposts(q))==1,'original absent/changed or duplicate'
                old=next(m for m in q if m.id==old_id)
                old_photo_id=old.photo.id
                entities=list(old.entities or [])
                old_sig=sig(entities)
                old_bytes=await user.download_media(old,bytes)
                assert isinstance(old_bytes,bytes) and old_bytes,'original photo unavailable'
                photo=find_photo_by_url(row[8])
                assert photo and photo.getvalue(),'source photo missing'
                assert safe_time(d) and verify_row(sheet,n,row),'row changed before inline query'
                q=await queue()
                assert await oldmatches(q) and len(sameposts(q))==1,'queue changed'
                nonce='publisher-'+uuid.uuid4().hex
                pending={'nonce':nonce,'photo':photo,'text':row[3],'pairs':pairs,'entities':entities}
                try:
                    results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=bot_entity,peer=chan,query=nonce,offset='')),timeout=60)
                finally:
                    pending=None
                assert len(results.results)==1,'unexpected inline result count'
                selected=results.results[0]
                assert selected.id==nonce and getattr(selected,'photo',None),'inline photo missing'
                payload=selected.send_message
                def entity_meta(ents):
                    return [(type(e).__name__,e.offset,e.length,hashlib.sha256(str(getattr(e,'url','')).encode()).hexdigest()[:10]) for e in ents or []]
                print('OLD ENTITIES',entity_meta(entities))
                print('NEW ENTITIES',entity_meta(payload.entities))
                print('PAYLOAD',payload.message==row[3],two_rows_match(payload,pairs))
                print('DIAGNOSTIC ONLY, NO CHANNEL SEND')
                return
            except Exception as exc:
                pending=None
                reason=str(exc) if isinstance(exc,AssertionError) else type(exc).__name__
                print('FAIL',postid,old_id,new_id,reason)
                failed.append((postid,old_id,new_id,reason))
                seconds=getattr(exc,'seconds',0)
                if seconds:
                    print('FLOODWAIT',seconds,'seconds')
                    if seconds>45:
                        print('Stopping this run to respect Telegram rate limit')
                        break
                    await asyncio.sleep(seconds+2)
            await asyncio.sleep(15)
        print('BATCH_RESULT',json.dumps({'success':successes,'failed':failed,'remaining':[r['row'][4]+':'+r['row'][0] for r in EXPECTED if r['row'][4]+':'+r['row'][0] not in {x[0] for x in successes+failed}]},ensure_ascii=False))
        if failed or len(successes)!=len(EXPECTED): raise RuntimeError('One or more approved rows not completed; see exact IDs, do not rerun without read-only reconciliation')
    finally:
        pending=None
        await inlinebot.disconnect()
        await user.disconnect()
asyncio.run(main())
