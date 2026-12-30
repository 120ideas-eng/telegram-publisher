import asyncio
import hashlib
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from google.oauth2.service_account import Credentials
from telethon import TelegramClient, functions, types
from telethon.sessions import StringSession
from inline_buttons import markup_matches, send_inline_photo
from photo_drive import find_photo_by_url
from rich_text import entity_specs, read_cell, canonical

TZ = ZoneInfo("Europe/Berlin")
WHEN = datetime(2026, 12, 30, 5, 30, tzinfo=TZ)
OLD_ID = 429
ROW = 28
PARA = "Усі, хто любить готувати, беріть із собою ніж і дошку для нарізання. Адже який же кухар без свого ножа? 😉"
PHOTO = "https://drive.google.com/file/d/1BB5icEbae94f_RZP2plX-C2XMt5dSgYD/view"
PAIRS = (("Зареєструватися","https://myberlin.online/?event=H-20261230-0061"),("Які феєрверки дозволено купувати?","https://myberlin.online/berlin-life/silvester-sicherheit"))
KINDS = {types.MessageEntityBold:"bold", types.MessageEntityItalic:"italic", types.MessageEntityUnderline:"underline", types.MessageEntityStrike:"strike", types.MessageEntityTextUrl:"link"}
CLASS = {v:k for k,v in KINDS.items()}

def sig(es):
    return canonical([(KINDS[type(e)], e.offset, e.length, getattr(e,"url","")) for e in es or [] if type(e) in KINDS])

def wire(es):
    return sorted(bytes(e) for e in es or [])

def sha(b):
    return hashlib.sha256(b).hexdigest()

def time_safe():
    return (WHEN-datetime.now(TZ)).total_seconds()>7200

def readrow(sh):
    return (sh.row_values(ROW)+[""]*14)[:14]

def entities_for(specs):
    return [CLASS[k](i,n,u) if k=="link" else CLASS[k](i,n) for k,i,n,u in specs]

def snapshot(m):
    return m.date, m.message, getattr(m.photo,"id",None), wire(m.entities), bytes(m.reply_markup) if m.reply_markup else None

async def main():
    assert time_safe(), "Safety cutoff reached; no writes"
    sh=gspread.authorize(Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),scopes=["https://www.googleapis.com/auth/spreadsheets"])).open_by_key("1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo").get_worksheet_by_id(840002)
    assert sh.title=="2. HORIZONT"
    row=readrow(sh)
    assert row[:3]==["27","30.12.2026","5:30:00"] or row[:3]==["27","30.12.2026","05:30:00"]
    assert row[4:7]==["HorizontHilfe","Запланировано","429"] and row[8]==PHOTO and row[9]=="Обновить"
    assert tuple(zip(row[10::2],row[11::2]))==PAIRS
    text=row[3]
    assert text.count(PARA)==1 and text.startswith("🎄 За день до Нового року") and len(text.encode("utf-16-le"))//2<=1024
    added=PARA+"\n\n"
    assert text.count(added)==1
    old_text=text.replace(added,"",1)
    specs=entity_specs(read_cell(sh,ROW),text)
    desired=entities_for(specs)
    wanted=sig(desired)
    start=len(text[:text.index(added)].encode("utf-16-le"))//2
    delta=len(added.encode("utf-16-le"))//2
    word_start=len(text[:text.index("свого",text.index(PARA))].encode("utf-16-le"))//2
    assert ("italic",word_start,5,"") in wanted
    old_specs=[]
    for k,i,n,u in specs:
        if i+n<=start: old_specs.append((k,i,n,u))
        elif i>=start+delta: old_specs.append((k,i-delta,n,u))
        elif i>=start and i+n<=start+delta: assert (k,i,n,u)==("italic",word_start,5,"")
        else: raise RuntimeError("Unexpected overlap; no writes")
    expected_old=canonical(old_specs)
    def same():
        return time_safe() and row_unchanged()
    def row_unchanged():
        return readrow(sh)==row and canonical(entity_specs(read_cell(sh,ROW),text))==wanted
    user=TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"]),int(os.environ["TELEGRAM_API_ID"]),os.environ["TELEGRAM_API_HASH"])
    try:
        await user.connect()
        user.flood_sleep_threshold=0
        assert await user.is_user_authorized()
        dest=await user.get_entity("HorizontHilfe")
        assert isinstance(dest,types.Channel) and (dest.username or "").lower()=="horizonthilfe"
        perm=await user.get_permissions(dest,"me")
        assert perm.is_creator or (perm.is_admin and getattr(perm.participant.admin_rights,"post_messages",False))
        chan=await user.get_input_entity(dest)
        async def queue():
            return (await user(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))).messages
        q=await queue()
        ids={m.id for m in q}
        olds=[m for m in q if m.id==OLD_ID]
        assert len(olds)==1
        old=olds[0]
        assert old.date==WHEN and old.message==old_text and old.photo and markup_matches(old,PAIRS)
        assert sig(old.entities)==expected_old,"Original entities differ; no writes"
        assert not any(m.id!=OLD_ID and (m.message==text or m.message==old_text) for m in q)
        baseline={m.id:snapshot(m) for m in q if m.id!=OLD_ID}
        oldstate=snapshot(old)
        oldbytes=await user.download_media(old,bytes)
        assert oldbytes
        oldhash=sha(oldbytes)
        photo=find_photo_by_url(PHOTO)
        assert photo and same()
        print("PREFLIGHT confirmed channel, old ID, old text, timestamp, photo, both buttons, and scoped row; other scheduled count",len(baseline),flush=True)
        sent_id=None
        try:
            sent=await send_inline_photo(user,chan,text,photo,WHEN,desired,PAIRS,same,sig)
            sent_id=sent.id
            assert sent_id not in ids
            q=await queue()
            matches=[m for m in q if m.id==sent_id]
            assert len(matches)==1
            r=matches[0]
            assert r.date==WHEN and r.message==text and r.photo and sig(r.entities)==wanted and markup_matches(r,PAIRS)
            assert sha(await user.download_media(r,bytes))==oldhash,"Photo bytes differ"
            assert {m.id:snapshot(m) for m in q if m.id not in (OLD_ID,sent_id)}==baseline
            assert len([m for m in q if m.id==OLD_ID and snapshot(m)==oldstate])==1
            assert same()
            print("REPLACEMENT fully checked before original removal; new ID",sent_id,flush=True)
            await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[OLD_ID]))
            q=await queue()
            assert not any(m.id==OLD_ID for m in q)
            a=[m for m in q if m.id==sent_id and m.date==WHEN and m.message==text and m.photo and sig(m.entities)==wanted and markup_matches(m,PAIRS)]
            assert len(a)==1 and sha(await user.download_media(a[0],bytes))==oldhash
            assert {m.id:snapshot(m) for m in q if m.id!=sent_id}==baseline
            assert len([m for m in q if m.message in (text,old_text)])==1 and row_unchanged()
            sh.batch_update([{'range':f'G{ROW}','values':[[str(sent_id)]]},{'range':f'J{ROW}','values':[['']]}],value_input_option="RAW")
            readback=readrow(sh)
            expected=list(row); expected[6]=str(sent_id); expected[9]=""
            assert readback==expected
            assert canonical(entity_specs(read_cell(sh,ROW),text))==wanted
            print("CONFIRMED HORIZONT replacement",sent_id,"30.12.2026 05:30 Berlin; one exact caption, original photo bytes, two buttons, all other scheduled posts unchanged; G28/J28 checked",flush=True)
        except Exception as exc:
            print("STOP",type(exc).__name__,flush=True)
            q=await queue()
            original=[m for m in q if m.id==OLD_ID and snapshot(m)==oldstate]
            if original:
                owned=[m for m in q if m.id not in ids and m.date==WHEN and m.message==text and markup_matches(m,PAIRS)]
                if sent_id is not None:
                    owned=[m for m in q if m.id==sent_id and m.id not in ids]
                if len(owned)==1:
                    await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[owned[0].id]))
                    after=await queue()
                    assert any(m.id==OLD_ID and snapshot(m)==oldstate for m in after)
                    assert not any(m.id==owned[0].id for m in after)
                    print("ROLLBACK complete; original retained",flush=True)
                else:
                    print("Original retained; no uniquely identified newly created ID to remove",flush=True)
            else:
                print("Original absent; replacement NOT deleted; verify queue/sheet before any retry",flush=True)
            raise
    finally:
        await user.disconnect()

asyncio.run(main())
