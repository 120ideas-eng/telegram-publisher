import asyncio, hashlib, io, os, json, time, uuid
from datetime import datetime
from PIL import Image,ImageChops,ImageStat
from zoneinfo import ZoneInfo
import gspread
from gspread.exceptions import APIError
from google.oauth2.service_account import Credentials
from telethon import TelegramClient, Button, events, functions, types
from telethon.sessions import StringSession
from inline_buttons import markup_matches, bot_settings, url_sig
from publisher_safety import parse_schedule
from photo_drive import find_photo_by_url

APPROVED=[{"n":2,"id":"1","tg":"308","date":"29.12.2026","time":"5:30:00","pairs":[["Есть повод встретиться!","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/2411"]]},{"n":3,"id":"13","tg":"300","date":"30.12.2026","time":"15:00:00","pairs":[["Время узнать что-то новое","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/2397"]]},{"n":4,"id":"6","tg":"290","date":"01.01.2027","time":"05:30:00","pairs":[["Добавим красок в будни!","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/3192"]]},{"n":5,"id":"7","tg":"291","date":"1.1.2027","time":"18:00:00","pairs":[["Время для себя и новых знакомств","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/3240"]]},{"n":6,"id":"12","tg":"303","date":"04.01.2027","time":"05:30:00","pairs":[["А что у нас интересного?","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/3029"]]},{"n":7,"id":"2","tg":"309","date":"12.1.2027","time":"5:30:00","pairs":[["Не только дома и на работе","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/2674"]]},{"n":8,"id":"9","tg":"305","date":"15.01.2027","time":"05:30:00","pairs":[["Есть чем заняться!","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/3038"]]},{"n":9,"id":"10","tg":"306","date":"19.01.2027","time":"05:30:00","pairs":[["Открываем новые возможности","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/2597"]]},{"n":10,"id":"11","tg":"307","date":"26.01.2027","time":"05:30:00","pairs":[["Планы на ближайшие дни","https://myberlin.online/calendar"],["Берлин глазами своих","https://t.me/myberlin_online/2403"]]}]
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
        assert len(APPROVED)==9 and len({r['tg'] for r in APPROVED})==9
        await user.connect()
        user.flood_sleep_threshold=0
        assert await user.is_user_authorized(), 'user session unauthorized'
        targets={}
        for channel in ('HorizontHilfe',):
            dest=await user.get_entity(channel)
            assert isinstance(dest,types.Channel) and (dest.username or '').lower()==channel.lower(),'wrong channel'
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
        sheets={'HorizontHilfe':workbook.get_worksheet_by_id(840002)}
        assert sheets['HorizontHilfe'].title=='2. HORIZONT'
        assert all(sheet.row_values(1)[10:14]==['Текст кнопки','Ссылка кнопки','Текст кнопки 2','Ссылка кнопки 2'] for sheet in sheets.values())
        EXPECTED=[]
        for rec in APPROVED:
            row=(sheets['HorizontHilfe'].row_values(rec['n'])+['']*14)[:14]
            assert row[:3]==[rec['id'],rec['date'],rec['time']] and row[4:7]==['HorizontHilfe','Запланировано',rec['tg']],'approved identity changed'
            EXPECTED.append({'n':rec['n'],'row':row,'pairs':rec['pairs']})
        ALL_ROWS=EXPECTED
        EXPECTED=[r for r in ALL_ROWS if r['row'][6] in ('290','291')]
        assert len(EXPECTED)==2
        personal=await user.get_entity('myBerlin_online')
        assert isinstance(personal,types.Channel) and personal.username.lower()=='myberlin_online'
        mids=[int(r['pairs'][1][1].rsplit('/',1)[1]) for r in EXPECTED]
        pubs=await user.get_messages(personal,ids=mids)
        assert {m.id for m in pubs if isinstance(m,types.Message) and m.post}==set(mids),'personal links missing'
        chan=None
        async def queue():
            res=await user(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))
            assert hasattr(res,'messages'),'queue unavailable'
            return res.messages
        chan=targets['HorizontHilfe']
        q=await queue()
        ids={int(r['row'][6]) for r in ALL_ROWS}
        assert len(q)==len(ids)==9 and {m.id for m in q}==ids,'queue not exactly nine scheduled records'
        for rec in ALL_ROWS:
            row=rec['row'];m=next(x for x in q if x.id==int(row[6]))
            d=parse_schedule(row[1],row[2],TZ)
            assert m.date==d and m.message==row[3] and bool(m.photo),'scheduled record mismatch'
            if all(row[10:14]):
                pairs=[tuple(row[10:12]),tuple(row[12:14])]
                assert markup_matches(m,pairs) or two_rows_match(m,pairs),'unknown button configuration'
                print('PREFLIGHT',row[0],m.id,'button rows',len(m.reply_markup.rows))
            else:
                assert not m.reply_markup,'unrecorded buttons; stop before changing'
                print('PREFLIGHT',row[0],m.id,'no buttons')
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
            candidate_sha=None
            send_attempted=False
            deletion_attempted=False
            try:
                assert row[5]=='Запланировано' and row[6] and (all(row[10:14]) or not any(row[10:14])) and row[4]=='HorizontHilfe' and pairs[0][1]=='https://myberlin.online/calendar' and pairs[1][0]=='Берлин глазами своих','not approved scheduled source'
                assert len(pairs)==2 and safe_time(d),'invalid buttons or date too close'
                assert len(row[3].encode('utf-16-le'))//2<=1024,'caption too long'
                assert verify_row(sheet,n,row),'sheet row changed, stop this row'
                async def oldmatches(q):
                    a=[m for m in q if m.id==old_id]
                    return len(a)==1 and a[0].date==d and a[0].message==row[3] and bool(a[0].photo) and (old_photo_id is None or a[0].photo.id==old_photo_id) and (old_sig is None or sig(a[0].entities)==old_sig) and ((a[0].via_bot_id==bot.id and (markup_matches(a[0],old_pairs) or two_rows_match(a[0],old_pairs))) if all(row[10:14]) else not a[0].reply_markup)
                def sameposts(q): return [m for m in q if m.message==row[3] and m.date==d]
                async def newverify(m):
                    if m.id!=new_id or m.message!=row[3] or m.date!=d or not m.photo or m.photo.id!=new_photo_id or m.via_bot_id!=bot.id or sig(m.entities)!=old_sig or not two_rows_match(m,pairs): return False
                    b=await user.download_media(m,bytes)
                    return isinstance(b,bytes) and digest(b)==candidate_sha
                async def rollback_new(q):
                    # Only own newly scheduled candidate, never normal message deletion.
                    if not safe_time(d) or not await oldmatches(q):
                        print('REVIEW rollback unsafe',postid,old_id,new_id);return False
                    matches=[m for m in sameposts(q) if m.id!=old_id and m.via_bot_id==bot.id and two_rows_match(m,pairs)]
                    if new_id is not None: matches=[m for m in matches if m.id==new_id]
                    if not matches:
                        return len(sameposts(q))==1
                    if len(matches)!=1:
                        print('REVIEW ambiguous new copies',postid,old_id,new_id);return False
                    mid=matches[0].id
                    res=await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[mid]))
                    q2=await queue()
                    ok=positive_delete_ack(res,mid) and not any(m.id==mid for m in q2) and await oldmatches(q2) and len(sameposts(q2))==1
                    print('ROLLBACK',postid,'new only',mid,'confirmed' if ok else 'NOT confirmed')
                    return ok
                q=await queue()
                already=[m for m in q if m.id==old_id and m.date==d and m.message==row[3] and m.photo and two_rows_match(m,pairs)]
                if len(already)==1 and len(sameposts(q))==1:
                    assert list(row[10:14])==[v for pair in pairs for v in pair],'unexpected preexisting approved markup, review table';print('ALREADY TWO ROWS',postid,old_id);successes.append((postid,old_id,old_id));continue
                assert await oldmatches(q) and len(sameposts(q))==1,'original absent/changed or duplicate'
                old=next(m for m in q if m.id==old_id)
                old_photo_id=old.photo.id
                entities=list(old.entities or [])
                old_sig=sig(entities)
                old_bytes=await user.download_media(old,bytes)
                assert isinstance(old_bytes,bytes) and old_bytes,'original photo unavailable'
                if all(row[10:14]):
                    from telethon.errors import RPCError
                    markup=user.build_reply_markup([[Button.url(a,b)] for a,b in pairs])
                    try:
                        await user(functions.messages.EditMessageRequest(peer=chan,id=old_id,schedule_date=d,reply_markup=markup))
                    except RPCError as exc:
                        print('Native edit RPC',type(exc).__name__)
                    q=await queue(); a=[m for m in q if m.id==old_id]
                    assert len(a)==1 and len(sameposts(q))==1,'native edit queue changed'
                    m=a[0]
                    assert m.date==d and m.message==row[3] and m.photo.id==old_photo_id and sig(m.entities)==old_sig and m.via_bot_id==bot.id,'native edit changed unrelated state'
                    if two_rows_match(m,pairs):
                        assert verify_row(sheet,n,row),'sheet changed'
                        expected=list(row);expected[10:14]=[v for pair in pairs for v in pair]
                        sheet.batch_update([{'range':f'K{n}:N{n}','values':[expected[10:14]]}],value_input_option='RAW')
                        assert verify_row(sheet,n,expected),'table read-back mismatch'
                        successes.append((postid,old_id,old_id));print('PASS',postid,old_id,old_id,'native edit, exact text/photo/date/entities, two rows and sheet verified');continue
                    assert await oldmatches(q),'native edit returned unknown markup'
                photo=io.BytesIO(old_bytes);photo.name='original.jpg'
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
                assert payload.message==row[3] and sig(payload.entities)==old_sig and two_rows_match(payload,pairs),f'inline payload differs: text={payload.message==row[3]}, entities={sig(payload.entities)==old_sig}, markup={two_rows_match(payload,pairs)}'
                candidate_bytes=await user.download_media(selected.photo,bytes)
                assert isinstance(candidate_bytes,bytes) and candidate_bytes,'candidate unavailable'
                x=Image.open(io.BytesIO(old_bytes)).convert('RGB');y=Image.open(io.BytesIO(candidate_bytes)).convert('RGB')
                assert x.size==y.size==(600,600),'photo dimensions differ'
                means=ImageStat.Stat(ImageChops.difference(x,y)).mean
                assert max(means)<=0.4,'compression difference above approved near-identical diagnostic limit'
                candidate_sha=digest(candidate_bytes)
                print('APPROVED JPEG RECOMPRESSION',postid,'dimensions',x.size,'mean pixel difference',means,'source SHA',digest(old_bytes),'candidate SHA',candidate_sha)
                assert safe_time(d) and verify_row(sheet,n,row),'row changed before send'
                q=await queue()
                assert await oldmatches(q) and len(sameposts(q))==1,'queue changed before send'
                send_attempted=True
                response=await user(functions.messages.SendInlineBotResultRequest(peer=chan,query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=d))
                u=list(getattr(response,'updates',[]) or [])
                if getattr(response,'update',None) is not None: u.append(response.update)
                created=[x.message for x in u if isinstance(x,types.UpdateNewScheduledMessage)]
                assert len(created)==1,'new scheduled acknowledgment absent'
                new_id=created[0].id
                new_photo_id=selected.photo.id
                assert getattr(created[0].photo,'id',None)==new_photo_id,'scheduled photo ID differs'
                q=await queue(); new=[m for m in q if m.id==new_id]
                assert len(new)==1 and await newverify(new[0]),'new photo SHA, text, date, entities, or buttons mismatch'
                assert await oldmatches(q) and len(sameposts(q))==2,'old changed or unexpected duplicates'
                assert verify_row(sheet,n,row) and safe_time(d),'row changed before original removal'
                q=await queue();new=[m for m in q if m.id==new_id]
                assert len(new)==1 and await newverify(new[0]) and await oldmatches(q) and len(sameposts(q))==2 and safe_time(d),'last verification failed'
                print('VERIFIED',postid,old_id,'->',new_id,'candidate photo SHA',candidate_sha,'entities',len(entities),'date',d.isoformat())
                deletion_attempted=True
                res=await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[old_id]))
                q=await queue()
                assert positive_delete_ack(res,old_id) and not any(m.id==old_id for m in q),'old deletion acknowledgment or queue mismatch'
                new=[m for m in q if m.id==new_id]
                assert len(new)==1 and await newverify(new[0]) and len(sameposts(q))==1,'new not unique after removal'
                assert verify_row(sheet,n,row),'sheet row changed after Telegram verification; manual reconciliation'
                expected=list(row);expected[6]=str(new_id)
                updates=[{'range':f'G{n}','values':[[str(new_id)]]}]
                expected[10:14]=[v for pair in pairs for v in pair]
                updates.append({'range':f'K{n}:N{n}','values':[expected[10:14]]})
                sheet.batch_update(updates,value_input_option='RAW')
                assert verify_row(sheet,n,expected),'table read-back mismatch'
                successes.append((postid,old_id,new_id))
                print('PASS',postid,old_id,new_id,d.isoformat(),'same original photo, approved JPEG recompression, exact entities, 2 buttons, sheet verified, 1 scheduled')
            except Exception as exc:
                pending=None
                reason=str(exc) if isinstance(exc,AssertionError) else type(exc).__name__
                print('FAIL',postid,old_id,new_id,reason)
                if send_attempted and not deletion_attempted:
                    try:
                        q=await queue()
                        if not await rollback_new(q):
                            print('REVIEW',postid,'new send/rollback outcome uncertain, inspect queue before retry')
                    except Exception as re:
                        print('REVIEW',postid,'new rollback uncertain',type(re).__name__)
                if deletion_attempted:
                    print('REVIEW',postid,'original deletion attempted; never retry automatically; inspect IDs',old_id,new_id)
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
        if not failed and len(successes)==len(EXPECTED):
            final=await queue()
            assert len(final)==9,'final queue count differs'
            replacements={old:new for _,old,new in successes}
            final_ids=set()
            for rec in ALL_ROWS:
                row=rec['row']; mid=replacements.get(int(row[6]),int(row[6]))
                final_ids.add(mid)
                match=[m for m in final if m.id==mid]
                assert len(match)==1 and match[0].message==row[3] and match[0].date==parse_schedule(row[1],row[2],TZ) and bool(match[0].photo) and two_rows_match(match[0],rec['pairs']),'final queue mismatch'
                latest=(sheets['HorizontHilfe'].row_values(rec['n'])+['']*14)[:14]
                exact=list(row);exact[6]=str(mid);exact[10:14]=[v for pair in rec['pairs'] for v in pair]
                assert latest==exact,'final table mismatch'
            assert len(final_ids)==9 and {m.id for m in final}==final_ids,'unexpected final ID or duplicate'
            print('FINAL VERIFIED 9/9, exactly nine unique scheduled records, two separate rows')
        if failed or len(successes)!=len(EXPECTED): raise RuntimeError('One or more approved rows not completed; see exact IDs, do not rerun without read-only reconciliation')
    finally:
        pending=None
        await inlinebot.disconnect()
        await user.disconnect()
asyncio.run(main())
