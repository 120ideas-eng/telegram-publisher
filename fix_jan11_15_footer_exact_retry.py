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
PLAN=[{"route":"nalogi_de","id":7,"tg":550,"emoji":"📄","links":["https://t.me/nalogi_de/405","https://t.me/saldo_de/410","https://t.me/myberlin_online/3339","https://myberlin.online/selbstndigkeit/freelance-platformy-germaniya"]},{"route":"saldo_de","id":22,"tg":576,"emoji":"","links":["https://t.me/nalogi_de/407","https://t.me/saldo_de/411","https://t.me/myberlin_online/3338","https://myberlin.online/berlin-life/berlin-parks-sady"]},{"route":"nalogi_de","id":25,"tg":551,"emoji":"","links":["https://t.me/nalogi_de/408","https://t.me/saldo_de/412","https://t.me/myberlin_online/3337","https://myberlin.online/berlin-life/telefon-doweria"]},{"route":"saldo_de","id":24,"tg":577,"emoji":"","links":["https://t.me/nalogi_de/409","https://t.me/saldo_de/413","https://t.me/myberlin_online/3336","https://myberlin.online/integration/niederlassungserlaubnis-germany"]},{"route":"nalogi_de","id":11,"tg":552,"emoji":"💶","links":["https://t.me/nalogi_de/410","https://t.me/saldo_de/415","https://t.me/myberlin_online/3335","https://myberlin.online/be-connected/streaming-dienste-germaniya"]}]
HASHES={"nalogi_de:550":["2c99f8b136beeafb6be9760b0be20f165b572fdb94efc92efda3f38b2a3f7753","decb13feb5b2a6e0ccda1b89dbee850b9e5ce2d420eae59a4fa1a5a62bed9fb2"],"nalogi_de:551":["b272c60e51f676ba694787a2f0efd6f0eec099130e2fb88bd947b0cc3f861f6a","7f16eef8bcd096ec8c5e59a615bbafcd18c6505f90be4f2e2fea1ac71c2beaa2"],"nalogi_de:552":["f0fea0767c57b0da1eb7d282b0804e279e4bee2bb93d41a333e902b2a2ce67d1","cd982b21c8fa0a32b2160c1d823f5e9e60ef03df3e05c8f4a8e9c503e064253a"],"saldo_de:576":["db676c145d5c2194b6c4fe3e383ce6e9535ec74fb2d61a0cb8cd4dd67f63d482","3c18dccdd9f3756002aa2fc541c1cc2712c59d13b9d4a61affde49b33f51290b"],"saldo_de:577":["3de4fbd4142f0de0fda16833c14657905bf7f6ec1b46c6df6f0bf7bab720e289","258094fec4ef247ff60cba8d8d3e12c5e96be79f5b5edb57c2a2c24d61187dd3"]}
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
