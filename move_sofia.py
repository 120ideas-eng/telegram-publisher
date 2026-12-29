import asyncio, hashlib, os, json
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from google.oauth2.service_account import Credentials
from telethon import TelegramClient, functions, types
from telethon.sessions import StringSession
from telethon.errors import RPCError
from inline_buttons import markup_matches, send_inline_photo
from photo_drive import find_photo_by_url

TZ=ZoneInfo('Europe/Berlin')
old=datetime(2027,1,4,5,30,tzinfo=TZ)
new=datetime(2027,1,4,15,0,tzinfo=TZ)
ID=418
def sig(es): return sorted(bytes(e) for e in es or [])
def dig(b): return hashlib.sha256(b).hexdigest()
def readrow(sh,n): return (sh.row_values(n)+['']*14)[:14]
def safe_time(d): return (d-datetime.now(TZ)).total_seconds()>7200

async def main():
    sh=gspread.authorize(Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])).open_by_key('1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo').get_worksheet_by_id(840002)
    assert sh.title=='2. HORIZONT'
    ns=[i for i,v in enumerate(sh.col_values(1),1) if v=='12']
    assert ns==[6]
    n=ns[0]; row=readrow(sh,n)
    assert row[0]=='12' and row[1]=='04.01.2027' and row[2]=='15:00:00' and row[4]=='HorizontHilfe' and row[5]=='Запланировано' and row[6]=='418' and row[9]=='Обновить'
    pairs=((row[10],row[11]),(row[12],row[13]))
    assert pairs==(('А что у нас интересного?','https://myberlin.online/calendar'),('Берлин глазами своих','https://t.me/myberlin_online/3029'))
    assert safe_time(old) and safe_time(new)
    def same(): return readrow(sh,n)==row and safe_time(new)
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        user.flood_sleep_threshold=0
        assert await user.is_user_authorized()
        dest=await user.get_entity('HorizontHilfe')
        assert isinstance(dest,types.Channel) and (dest.username or '').lower()=='horizonthilfe'
        perm=await user.get_permissions(dest,'me')
        assert perm.is_creator or (perm.is_admin and getattr(perm.participant.admin_rights,'post_messages',False))
        chan=await user.get_input_entity(dest)
        async def queue(): return (await user(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))).messages
        q=await queue(); a=[m for m in q if m.id==ID]; assert len(a)==1
        m=a[0]
        assert m.date in (old,new) and m.message==row[3] and m.photo and markup_matches(m,pairs)
        assert not [x for x in q if x.id!=ID and x.date==new]
        orig_sig=sig(m.entities); orig_photo=m.photo.id; old_bytes=await user.download_media(m,bytes); assert old_bytes
        if m.date==old:
            assert same()
            try: await user(functions.messages.EditMessageRequest(peer=chan,id=ID,schedule_date=new))
            except RPCError as ex: print('Date edit response:',type(ex).__name__)
        q=await queue(); a=[x for x in q if x.id==ID]; assert len(a)==1
        m=a[0]
        def same_old(x): return x.id==ID and x.message==row[3] and x.photo and x.photo.id==orig_photo and sig(x.entities)==orig_sig and markup_matches(x,pairs)
        assert same_old(m)
        final_id=ID
        if m.date==old:
            assert same() and not [x for x in q if x.date==new]
            photo=find_photo_by_url(row[8]); assert photo
            sent=await send_inline_photo(user,chan,row[3],photo,new,list(m.entities or []),pairs,same,sig)
            final_id=sent.id
            q=await queue(); candidates=[x for x in q if x.id==final_id]
            old_present=[x for x in q if same_old(x) and x.date==old]
            assert len(candidates)==1 and len(old_present)==1
            r=candidates[0]
            valid=(r.date==new and r.message==row[3] and r.photo and sig(r.entities)==orig_sig and markup_matches(r,pairs) and dig(await user.download_media(r,bytes))==dig(old_bytes))
            if not valid or not same():
                await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[final_id]))
                assert any(same_old(x) for x in await queue()) and not any(x.id==final_id for x in await queue())
                raise RuntimeError('Replacement differs; original retained')
            await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[ID]))
            q=await queue()
            assert not any(x.id==ID for x in q)
        else:
            assert m.date==new and dig(await user.download_media(m,bytes))==dig(old_bytes)
        q=await queue(); a=[x for x in q if x.id==final_id and x.date==new and x.message==row[3] and x.photo and sig(x.entities)==orig_sig and markup_matches(x,pairs)]
        assert len(a)==1 and dig(await user.download_media(a[0],bytes))==dig(old_bytes)
        assert len([x for x in q if x.date==new])==1 and same()
        sh.batch_update([{'range':f'G{n}','values':[[str(final_id)]]},{'range':f'J{n}','values':[['']]}],value_input_option='RAW')
        r=readrow(sh,n)
        assert r[6]==str(final_id) and not r[9] and r[2]=='15:00:00'
        print('CONFIRMED SOFIA',final_id,'2027-01-04 15:00, two rows, unchanged photo and text')
    finally:
        await user.disconnect()
asyncio.run(main())
