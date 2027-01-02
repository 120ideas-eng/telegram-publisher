import os,json,hashlib,copy,asyncio,io,time,re
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
import gspread
from google.oauth2.service_account import Credentials
from telethon import TelegramClient,functions,types
from telethon.sessions import StringSession
from telethon.errors import RPCError,FloodWaitError
from inline_buttons import styled_markup,markup_matches,send_inline_photo
from publisher_safety import parse_schedule
from rich_text import read_cell,entity_specs,canonical
from photo_drive import find_photo_by_url
PLAN=[{"route":"nalogi_de","id":17,"tg":521,"emoji":"🏠","links":["https://t.me/nalogi_de/400","https://t.me/saldo_de/400","https://t.me/myberlin_online/971","https://myberlin.online/geld/strukturierung-dokumente"]},{"route":"saldo_de","id":13,"tg":540,"emoji":"","links":["https://t.me/nalogi_de/401","https://t.me/saldo_de/402","https://t.me/myberlin_online/662","https://myberlin.online/geld/nalogi-v-germanii-chto-mozhno-spisat"]},{"route":"nalogi_de","id":15,"tg":519,"emoji":"🕒","links":["https://t.me/nalogi_de/402","https://t.me/saldo_de/405","https://t.me/myberlin_online/2029","https://myberlin.online/berlin-life/views"]},{"route":"saldo_de","id":17,"tg":544,"emoji":"","links":["https://t.me/nalogi_de/403","https://t.me/saldo_de/408","https://t.me/myberlin_online/2765","https://myberlin.online/selbstndigkeit/buchfuhrung"]},{"route":"saldo_de","id":18,"tg":546,"emoji":"","links":["https://t.me/nalogi_de/404","https://t.me/saldo_de/409","https://t.me/myberlin_online/1504","https://myberlin.online/selbstndigkeit/ecommerce-zahlen-deutschland"]}]
HASHES={"nalogi_de:519":["74540e96995d6e1bcbaaaf907cd222140364b4577f1eef2980440cbbe960bd45","6ffe4a3c6961a71896513b7ed2b6da0a4ecde3e0e69942c0d2e4912940cd00eb"],"nalogi_de:521":["57e3269e79750258b2ec4bfbc027f2b0f75f701e5eb4553b87bf833b67119712","cda674b63b9acabb7c42657d249bb629fb5bd3472703131f94bcaf5a957ca76c"],"saldo_de:540":["600d30340a56d65edbcd76571b38ba42c1a9cd0f3ab521c9ebd6cd0d22edd855","6c6687deee8a982ba7c9e66d3fde65459b84fbcfb3ddb841c55ec1ab33a246a2"],"saldo_de:544":["7a7fe2b2a0ea4550963555ac2e29b73fba94f46ede3cb68df9d30df8371fed36","bf39a1eb9161897e7383a3fe1ff78b5c1562640a0b998ba90e05dfca7000512e"],"saldo_de:546":["366cb43fcd373875ee982185b114b39257a1cc1386d98d06cd12922aa4086381","4944734b684b156466c167748da5eebf71dd559547bbcc8ece0994dbf8f3313b"]}
TZ=ZoneInfo('Europe/Berlin')
LABELS=['@Налоги_de','@Бухгалтерия_de','@Теперь я живу в Берлине','www.myBERLIN.online']
def sig(es):return sorted(bytes(e) for e in es or [])
def sha(b):return hashlib.sha256(b).hexdigest()
def u16(s):return len(s.encode('utf-16-le'))//2
def rowat(s,n):return (s.row_values(n)+['']*14)[:14]
def safe(d):return (d-datetime.now(TZ)).total_seconds()>7200
def ack_delete(res,mid):
    a=[x for x in getattr(res,'updates',[]) if isinstance(x,types.UpdateDeleteScheduledMessages) and mid in x.messages]
    return len(a)==1 and not getattr(a[0],'sent_messages',None)
def normalize(es):
    kinds={'MessageEntityBold':'bold','MessageEntityItalic':'italic','MessageEntityUnderline':'underline','MessageEntityStrike':'strike','MessageEntityTextUrl':'link'}
    return canonical([(kinds[type(e).__name__],e.offset,e.length,getattr(e,'url','')) for e in es or [] if type(e).__name__ in kinds])
def desired(row,cell,m,rec):
    txt=row[3];newtxt=txt
    assert cell['formattedValue']==txt and m.message==txt
    assert canonical(entity_specs(cell,txt))==normalize(m.entities),'sheet entity mismatch'
    if rec['emoji']:
        tail='\n'.join('✈️ '+l for l in LABELS[:3])
        assert txt.count(tail)==1
        newtxt=txt.replace(tail,tail.replace('✈️',rec['emoji']))
        assert u16(newtxt)==u16(txt)
    runs=copy.deepcopy(cell['textFormatRuns']); ents=copy.deepcopy(list(m.entities or []))
    for label,url in zip(LABELS,rec['links']):
        start=u16(txt[:txt.rindex(label)]); end=start+u16(label)
        found=[e for e in ents if isinstance(e,types.MessageEntityTextUrl) and e.offset<=start and e.offset+e.length>=end]
        assert len(found)==1
        found[0].url=url
        ri=[i for i,r in enumerate(runs) if r.get('startIndex',0)<=start and (runs[i+1].get('startIndex',0) if i+1<len(runs) else u16(txt))>=end and r.get('format',{}).get('link',{}).get('uri')]
        assert len(ri)==1
        runs[ri[0]]['format']['link']['uri']=url
    check=copy.deepcopy(cell);check['formattedValue']=newtxt;check['textFormatRuns']=runs
    assert canonical(entity_specs(check,newtxt))==normalize(ents)
    assert u16(newtxt)<=1024
    return newtxt,runs,ents
async def main():
    cli=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    await cli.connect();cli.flood_sleep_threshold=0
    assert await cli.is_user_authorized()
    bot=await cli.get_entity('myBERLIN_media_bot');assert bot.bot and bot.username.lower()=='myberlin_media_bot'
    book=gspread.authorize(Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])).open_by_key('1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo')
    sheets={'nalogi_de':book.get_worksheet_by_id(840003),'saldo_de':book.get_worksheet_by_id(840004)}
    channels={n:await cli.get_entity(n) for n in ('nalogi_de','saldo_de','myberlin_online')}
    assert all(c.username.lower()==n for n,c in channels.items())
    # All public footer links verified before any write, not counted as views or reacted to.
    for n,c in channels.items():
        ids=sorted({int(u.rsplit('/',1)[1]) for rec in PLAN for u in rec['links'][:3] if urlsplit(u).path.split('/')[1].lower()==n})
        msgs=await cli.get_messages(c,ids=ids)
        assert {m.id for m in msgs if isinstance(m,types.Message) and m.post}==set(ids),f'published links unavailable {n}'
    print('PUBLIC FOOTER LINKS VERIFIED',flush=True)
    async def queue(chan):
        q=await cli(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))
        return list(q.messages)
    facts=[]
    for rec in PLAN:
        sh=sheets[rec['route']]; chan=channels[rec['route']]
        hits=[i for i,v in enumerate(sh.col_values(1),1) if v==str(rec['id'])]
        assert len(hits)==1
        n=hits[0];row=rowat(sh,n);mid=rec['tg'];d=parse_schedule(row[1],row[2],TZ)
        assert row[6]==str(mid) and row[5]=='Запланировано' and row[4]==rec['route'] and not row[9] and safe(d)
        q=await queue(chan);a=[m for m in q if m.id==mid]
        assert len(a)==1
        old=a[0];pairs=(tuple(row[10:12]),tuple(row[12:14]))
        assert old.date==d and old.photo and old.via_bot_id==bot.id and markup_matches(old,pairs) and old.message==row[3]
        assert len([m for m in q if m.date==d])==1
        cell=read_cell(sh,n); text,runs,entities=desired(row,cell,old,rec)
        image=await cli.download_media(old,bytes);assert image and [sha(image),sha(old.message.encode())]==HASHES[rec['route']+':'+str(mid)]
        facts.append((rec,sh,chan,n,row,cell,d,old,pairs,text,runs,entities,image))
    print('PREFLIGHT VERIFIED',len(facts),flush=True)
    native_ok=None
    for rec,sh,chan,n,row,cell,d,old,pairs,text,runs,entities,image in facts:
        mid=old.id;newid=None;sent_attempt=False;delete_attempt=False
        def unchanged_row():
            return rowat(sh,n)==row and read_cell(sh,n).get('textFormatRuns')==cell.get('textFormatRuns') and safe(d)
        def oldmatch(m):
            return m.id==mid and m.date==d and m.message==old.message and m.photo and m.photo.id==old.photo.id and sig(m.entities)==sig(old.entities) and bytes(m.reply_markup)==bytes(old.reply_markup) and m.via_bot_id==bot.id
        async def verify(m):
            return m.date==d and m.message==text and m.photo and m.via_bot_id==bot.id and sig(m.entities)==sig(entities) and markup_matches(m,pairs,check_style=True) and sha(await cli.download_media(m,bytes))==sha(image)
        async def rollback():
            q=await queue(chan); original=[m for m in q if oldmatch(m)]
            candidates=[m for m in q if m.id!=mid and m.date==d and m.message==text and m.via_bot_id==bot.id and markup_matches(m,pairs,check_style=True)]
            if newid is not None:candidates=[m for m in candidates if m.id==newid]
            if len(original)!=1 or not safe(d):return False
            if len(candidates)==0:return len([m for m in q if m.date==d])==1
            if len(candidates)!=1:return False
            rm=candidates[0].id
            res=await cli(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[rm]))
            q=await queue(chan)
            return ack_delete(res,rm) and len([m for m in q if m.date==d])==1 and any(oldmatch(m) for m in q) and not any(m.id==rm for m in q)
        def table_write(newid):
            assert unchanged_row()
            data=[{'updateCells':{'range':{'sheetId':sh.id,'startRowIndex':n-1,'endRowIndex':n,'startColumnIndex':3,'endColumnIndex':4},'rows':[{'values':[{'userEnteredValue':{'stringValue':text},'textFormatRuns':runs}]}],'fields':'userEnteredValue,textFormatRuns'}}]
            if newid!=mid:
                data.append({'updateCells':{'range':{'sheetId':sh.id,'startRowIndex':n-1,'endRowIndex':n,'startColumnIndex':6,'endColumnIndex':7},'rows':[{'values':[{'userEnteredValue':{'stringValue':str(newid)}}]}],'fields':'userEnteredValue'}})
            book.batch_update({'requests':data})
            expected=row.copy();expected[3]=text;expected[6]=str(newid)
            assert rowat(sh,n)==expected and read_cell(sh,n)['textFormatRuns']==runs,'REVIEW TABLE write readback differs'
        try:
            q=await queue(chan);assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==1 and unchanged_row()
            if native_ok is not False:
                try:
                    await cli(functions.messages.EditMessageRequest(peer=chan,id=mid,message=text,entities=entities,reply_markup=styled_markup(pairs),schedule_date=d))
                except FloodWaitError: raise
                except RPCError as exc:print('NATIVE RPC',rec['route'],mid,type(exc).__name__,flush=True)
                q=await queue(chan);a=[m for m in q if m.id==mid];assert len(a)==1 and len([m for m in q if m.date==d])==1
                if await verify(a[0]) and a[0].photo.id==old.photo.id:
                    native_ok=True;table_write(mid);print('PASS NATIVE',rec['route'],rec['id'],mid,flush=True)
                    await asyncio.sleep(8);continue
                assert oldmatch(a[0]),'REVIEW native edit partial/unknown state'
                native_ok=False
            # Reuse original Drive image if available. Exact decoded Telegram bytes required.
            photo=find_photo_by_url(row[8]);assert photo and photo.getvalue()
            q=await queue(chan);assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==1 and unchanged_row()
            sent_attempt=True
            new=await send_inline_photo(cli,chan,text,photo,d,entities,pairs,unchanged_row,sig)
            newid=new.id
            q=await queue(chan); a=[m for m in q if m.id==newid]
            assert len(a)==1 and await verify(a[0]),'new copy verification failed'
            assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==2 and unchanged_row()
            print('NEW COPY VERIFIED',rec['route'],rec['id'],mid,newid,flush=True)
            delete_attempt=True
            res=await cli(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[mid]))
            q=await queue(chan);a=[m for m in q if m.id==newid]
            assert ack_delete(res,mid) and not any(m.id==mid for m in q) and len(a)==1 and await verify(a[0]) and len([m for m in q if m.date==d])==1
            table_write(newid)
            print('PASS REPLACEMENT',rec['route'],rec['id'],mid,newid,'photo SHA exact, full entities, blue first and neutral second, sheet verified',flush=True)
        except Exception as exc:
            print('REVIEW',rec['route'],rec['id'],mid,newid,type(exc).__name__,str(exc) if isinstance(exc,AssertionError) else '',flush=True)
            if sent_attempt and not delete_attempt:
                print('ROLLBACK NEW ONLY',await rollback(),flush=True)
            raise
        await asyncio.sleep(15)
    await cli.disconnect()
    print('SUCCESS ALL',len(facts),flush=True)
asyncio.run(main())
