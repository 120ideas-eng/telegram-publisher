import asyncio,hashlib,os,json,uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from google.oauth2.service_account import Credentials
from telethon import TelegramClient,Button,events,functions,types
from telethon.sessions import StringSession
from inline_buttons import markup_matches,bot_settings
from publisher_safety import parse_schedule
from photo_drive import find_photo_by_url

SOURCE=["12","04.01.2027","05:30:00","🌸 Приглашаем познакомиться с китайской метафизикой!\n\nВступительная лекция школы восточных учений Enoya\n\nВместе с аналитиком-прогнозистом Софией Пепениной поговорим о том, что представляет собой китайская метафизика, познакомимся с различными школами и направлениями.\n\nВ программе:\n• Фен-шуй и организация пространства\n• Ба-цзы и анализ жизненных потенциалов\n• Китайские прогнозы и коррекция\n• Основные школы и направления восточных учений\n\nЭто возможность познакомиться с новым для себя миром знаний, задать вопросы и понять, интересно ли вам дальнейшее обучение.\n\nТакже обсудим расписание будущих занятий и сформируем учебную группу.\n\n📅 10.01.2027, воскресенье\n⏰ 16:00–18:00\n📍 Raum für Beteiligung, Dominicusstraße 11, 10823 Berlin (Schöneberg)\n💶 Участие бесплатное в рамках проекта HORIZONT\n\n📝 Регистрация в личных сообщениях у Софии: @Tiantan13\n🔗 Подробнее на сайте\n\nБудем рады встрече! 🌸\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","297","","https://drive.google.com/file/d/1N8WJEvjSG70VrE_jsw56DQavBexa1J-R/view","","Календарь встреч HORIZONT’а","https://myberlin.online/calendar","Полистать канал о Берлине","https://t.me/myBerlin_online"]
TZ=ZoneInfo('Europe/Berlin')
TARGET=datetime(2026,12,30,15,0,tzinfo=TZ)
SOURCE_TIME=parse_schedule(SOURCE[1],SOURCE[2],TZ)
PAIRS=[tuple(SOURCE[10:12]),tuple(SOURCE[12:14])]
def sig(es):return sorted(bytes(e) for e in es or [])
def digest(b):return hashlib.sha256(b).hexdigest()
def norm(row):return (row+['']*14)[:14]
def ack(res,mid):
    u=list(getattr(res,'updates',[]) or [])
    if getattr(res,'update',None) is not None:u.append(res.update)
    a=[x for x in u if isinstance(x,types.UpdateDeleteScheduledMessages) and mid in x.messages]
    return len(a)==1 and not getattr(a[0],'sent_messages',None)
async def main():
    api_id=int(os.environ['TELEGRAM_API_ID']); api_hash=os.environ['TELEGRAM_API_HASH']
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),api_id,api_hash)
    inlinebot=TelegramClient(StringSession(),api_id,api_hash)
    pending=None;new_id=None;sheet_write_attempted=False
    try:
        await user.connect();assert await user.is_user_authorized()
        user.flood_sleep_threshold=0
        dest=await user.get_entity('HorizontHilfe')
        assert isinstance(dest,types.Channel) and dest.username.lower()=='horizonthilfe'
        rights=await user.get_permissions(dest,'me')
        assert rights.is_creator or (rights.is_admin and getattr(rights.participant.admin_rights,'post_messages',False))
        chan=await user.get_input_entity(dest)
        token,name=bot_settings()
        await inlinebot.start(bot_token=token);bot=await inlinebot.get_me()
        assert bot.bot and bot.username.lower()==name=='myberlin_media_bot'
        bot_entity=await user.get_input_entity(name);me=await user.get_me()
        creds=Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
        wb=gspread.authorize(creds).open_by_key('1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo')
        sh=wb.get_worksheet_by_id(840002)
        assert sh.title=='2. HORIZONT'
        before=sh.get_all_values()
        assert len(before)==13 and norm(before[4])==SOURCE
        assert max(int(r[0]) for r in before[1:] if r[0])==12 and not any(r[0]=='13' for r in before[1:])
        assert before[1][0]=='1' and before[1][1]=='29.12.2026'
        assert not any(len(r)>2 and r[1] and r[2] and parse_schedule(r[1],r[2],TZ)==TARGET for r in before[1:])
        async def queue():return (await user(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))).messages
        q=await queue()
        source=[m for m in q if m.id==297 and m.date==SOURCE_TIME and m.message==SOURCE[3] and m.photo and markup_matches(m,PAIRS)]
        assert len(source)==1 and len([m for m in q if m.message==SOURCE[3]])==1 and not any(m.date==TARGET for m in q),'source/target ambiguity'
        old=source[0]
        old_bytes=await user.download_media(old,bytes)
        assert isinstance(old_bytes,bytes) and old_bytes
        old_sig=sig(old.entities)
        file=find_photo_by_url(SOURCE[8]);assert file and file.getvalue()
        @inlinebot.on(events.InlineQuery)
        async def answer(event):
            p=pending
            if p is None or event.sender_id!=me.id or event.text!=p['nonce']:return
            p['photo'].seek(0)
            result=await event.builder.photo(p['photo'],id=p['nonce'],text=SOURCE[3],parse_mode=None,buttons=[Button.url(a,b) for a,b in PAIRS])
            result.send_message.entities=list(old.entities or [])
            await event.answer([result],cache_time=0,private=True)
        nonce='publisher-repeat-'+uuid.uuid4().hex;pending={'nonce':nonce,'photo':file}
        try:results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=bot_entity,peer=chan,query=nonce,offset='')),timeout=60)
        finally:pending=None
        assert len(results.results)==1
        selected=results.results[0];payload=selected.send_message
        assert selected.id==nonce and selected.photo and payload.message==SOURCE[3] and sig(payload.entities)==old_sig and markup_matches(payload,PAIRS)
        assert sh.get_all_values()==before
        q=await queue()
        assert len([m for m in q if m.id==297 and m.date==SOURCE_TIME and m.message==SOURCE[3] and m.photo.id==old.photo.id and sig(m.entities)==old_sig and markup_matches(m,PAIRS)])==1 and not any(m.date==TARGET for m in q)
        assert (TARGET-datetime.now(TZ)).total_seconds()>7200
        response=await user(functions.messages.SendInlineBotResultRequest(peer=chan,query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=TARGET))
        u=list(getattr(response,'updates',[]) or [])
        if getattr(response,'update',None) is not None:u.append(response.update)
        created=[x.message for x in u if isinstance(x,types.UpdateNewScheduledMessage)]
        assert len(created)==1;new_id=created[0].id
        q=await queue()
        new=[m for m in q if m.id==new_id and m.date==TARGET and m.message==SOURCE[3] and m.photo and m.photo.id==selected.photo.id and sig(m.entities)==old_sig and markup_matches(m,PAIRS) and m.via_bot_id==bot.id]
        assert len(new)==1 and len([m for m in q if m.message==SOURCE[3]])==2 and len([m for m in q if m.date==TARGET])==1
        assert digest(await user.download_media(new[0],bytes))==digest(old_bytes)
        assert sh.get_all_values()==before
        print('VERIFIED NEW',new_id,'source remains',297,'photo SHA',digest(old_bytes))
        # One atomic spreadsheet update: insert row 3, copy former row 5 (now row 6), and update only ID/date/time/status/Telegram ID.
        sheetid=840002
        serial=(TARGET.date()-datetime(1899,12,30).date()).days
        req=[{'insertDimension':{'range':{'sheetId':sheetid,'dimension':'ROWS','startIndex':2,'endIndex':3},'inheritFromBefore':True}},
             {'copyPaste':{'source':{'sheetId':sheetid,'startRowIndex':5,'endRowIndex':6,'startColumnIndex':0,'endColumnIndex':14},'destination':{'sheetId':sheetid,'startRowIndex':2,'endRowIndex':3,'startColumnIndex':0,'endColumnIndex':14},'pasteType':'PASTE_NORMAL','pasteOrientation':'NORMAL'}}]
        for col,val in [(0,{'stringValue':'13'}),(1,{'numberValue':serial}),(2,{'numberValue':15/24}),(5,{'stringValue':'Запланировано'}),(6,{'stringValue':str(new_id)})]:
            req.append({'updateCells':{'start':{'sheetId':sheetid,'rowIndex':2,'columnIndex':col},'rows':[{'values':[{'userEnteredValue':val}]}],'fields':'userEnteredValue'}})
        sheet_write_attempted=True;wb.batch_update({'requests':req})
        after=sh.get_all_values()
        assert len(after)==len(before)+1 and after[:2]==before[:2] and after[3:]==before[2:],'untouched sheet rows differ'
        newrow=norm(after[2]);assert newrow[0]=='13' and parse_schedule(newrow[1],newrow[2],TZ)==TARGET and newrow[6]==str(new_id)
        assert newrow[3:6]==SOURCE[3:6] and newrow[7:14]==SOURCE[7:14]
        q=await queue()
        assert len([m for m in q if m.id==297 and m.date==SOURCE_TIME and m.message==SOURCE[3]])==1 and len([m for m in q if m.id==new_id and m.date==TARGET and m.message==SOURCE[3] and markup_matches(m,PAIRS)])==1
        print('PASS',13,new_id,TARGET.isoformat(),'source remains',12,297,SOURCE_TIME.isoformat(),'photo unchanged, exact entities/buttons, sheet verified, two intended dates')
    except Exception as exc:
        print('FAIL',type(exc).__name__,str(exc) if isinstance(exc,AssertionError) else '')
        if new_id is not None and not sheet_write_attempted:
            try:
                q=await queue()
                candidates=[m for m in q if m.id==new_id and m.date==TARGET and m.message==SOURCE[3] and m.via_bot_id==bot.id]
                original=[m for m in q if m.id==297 and m.date==SOURCE_TIME and m.message==SOURCE[3]]
                if len(candidates)==1 and len(original)==1 and (TARGET-datetime.now(TZ)).total_seconds()>7200:
                    res=await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[new_id]))
                    q=await queue()
                    print('ROLLBACK NEW ONLY',new_id,ack(res,new_id) and not any(m.id==new_id for m in q) and any(m.id==297 for m in q))
            except Exception as rollback_exc:print('REVIEW rollback',type(rollback_exc).__name__)
        elif new_id is not None:print('REVIEW SHEET/QUEUE',new_id,'sheet write attempted; inspect before retry')
        raise
    finally:
        pending=None
        await inlinebot.disconnect();await user.disconnect()
asyncio.run(main())
