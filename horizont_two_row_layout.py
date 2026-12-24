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

EXPECTED=[{"n":3,"row":["13","30.12.2026","15:00:00","🌸 Приглашаем познакомиться с китайской метафизикой!\n\nВступительная лекция школы восточных учений Enoya\n\nВместе с аналитиком-прогнозистом Софией Пепениной поговорим о том, что представляет собой китайская метафизика, познакомимся с различными школами и направлениями.\n\nВ программе:\n• Фен-шуй и организация пространства\n• Ба-цзы и анализ жизненных потенциалов\n• Китайские прогнозы и коррекция\n• Основные школы и направления восточных учений\n\nЭто возможность познакомиться с новым для себя миром знаний, задать вопросы и понять, интересно ли вам дальнейшее обучение.\n\nТакже обсудим расписание будущих занятий и сформируем учебную группу.\n\n📅 10.01.2027, воскресенье\n⏰ 16:00–18:00\n📍 Raum für Beteiligung, Dominicusstraße 11, 10823 Berlin (Schöneberg)\n💶 Участие бесплатное в рамках проекта HORIZONT\n\n📝 Регистрация в личных сообщениях у Софии: @Tiantan13\n🔗 Подробнее на сайте\n\nБудем рады встрече! 🌸\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","298","","https://drive.google.com/file/d/1N8WJEvjSG70VrE_jsw56DQavBexa1J-R/view","","Календарь встреч HORIZONT’а","https://myberlin.online/calendar","Полистать канал о Берлине","https://t.me/myBerlin_online"],"pairs":[["Календарь встреч HORIZONT’а","https://myberlin.online/calendar"],["Полистать канал о Берлине","https://t.me/myBerlin_online"]]},{"n":6,"row":["12","04.01.2027","05:30:00","🌸 Приглашаем познакомиться с китайской метафизикой!\n\nВступительная лекция школы восточных учений Enoya\n\nВместе с аналитиком-прогнозистом Софией Пепениной поговорим о том, что представляет собой китайская метафизика, познакомимся с различными школами и направлениями.\n\nВ программе:\n• Фен-шуй и организация пространства\n• Ба-цзы и анализ жизненных потенциалов\n• Китайские прогнозы и коррекция\n• Основные школы и направления восточных учений\n\nЭто возможность познакомиться с новым для себя миром знаний, задать вопросы и понять, интересно ли вам дальнейшее обучение.\n\nТакже обсудим расписание будущих занятий и сформируем учебную группу.\n\n📅 10.01.2027, воскресенье\n⏰ 16:00–18:00\n📍 Raum für Beteiligung, Dominicusstraße 11, 10823 Berlin (Schöneberg)\n💶 Участие бесплатное в рамках проекта HORIZONT\n\n📝 Регистрация в личных сообщениях у Софии: @Tiantan13\n🔗 Подробнее на сайте\n\nБудем рады встрече! 🌸\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","297","","https://drive.google.com/file/d/1N8WJEvjSG70VrE_jsw56DQavBexa1J-R/view","","Календарь встреч HORIZONT’а","https://myberlin.online/calendar","Полистать канал о Берлине","https://t.me/myBerlin_online"],"pairs":[["Календарь встреч HORIZONT’а","https://myberlin.online/calendar"],["Полистать канал о Берлине","https://t.me/myBerlin_online"]]}]
ALL_ROWS=[{"n":2,"row":["1","29.12.2026","5:30:00","🥂 Встречаем 2027 год на крыше в центре Берлина!\n\nHORIZONT и соседское сообщество «На районі» приглашают вас на новогоднюю вечеринку для всей семьи.\n\nКакой же Новый год без оливье, селёдки под шубой и мимозы? На нашем праздничном столе будут любимые новогодние салаты и другие угощения.\n\nБудем танцевать, играть, общаться, любоваться ночным Берлином с высоты и вместе встречать 2027 год!\n\nПриходите с детьми, друзьями или самостоятельно. Давайте проведём эту ночь вместе! ❤️\n\n📅 31.12.2026, четверг\n🕐 22:00–02:00\n📍 Spandauer Straße 2, 10178 Berlin\n\n💬 Регистрация и вопросы – Яна\n🔗 Подробнее на сайте\n\nПри финансовой поддержке Stadtteilkasse Alexanderplatz.\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","285","","https://drive.google.com/file/d/1b5FjitfKLqGrme-fE3zstnr23zm62RMk/view","","","","",""]},{"n":3,"row":["13","30.12.2026","15:00:00","🌸 Приглашаем познакомиться с китайской метафизикой!\n\nВступительная лекция школы восточных учений Enoya\n\nВместе с аналитиком-прогнозистом Софией Пепениной поговорим о том, что представляет собой китайская метафизика, познакомимся с различными школами и направлениями.\n\nВ программе:\n• Фен-шуй и организация пространства\n• Ба-цзы и анализ жизненных потенциалов\n• Китайские прогнозы и коррекция\n• Основные школы и направления восточных учений\n\nЭто возможность познакомиться с новым для себя миром знаний, задать вопросы и понять, интересно ли вам дальнейшее обучение.\n\nТакже обсудим расписание будущих занятий и сформируем учебную группу.\n\n📅 10.01.2027, воскресенье\n⏰ 16:00–18:00\n📍 Raum für Beteiligung, Dominicusstraße 11, 10823 Berlin (Schöneberg)\n💶 Участие бесплатное в рамках проекта HORIZONT\n\n📝 Регистрация в личных сообщениях у Софии: @Tiantan13\n🔗 Подробнее на сайте\n\nБудем рады встрече! 🌸\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","298","","https://drive.google.com/file/d/1N8WJEvjSG70VrE_jsw56DQavBexa1J-R/view","","Календарь встреч HORIZONT’а","https://myberlin.online/calendar","Полистать канал о Берлине","https://t.me/myBerlin_online"]},{"n":4,"row":["6","01.01.2027","05:30:00","🎉 С Новым, 2027 годом!\n\nПусть этот год принесёт вам и вашим близким здоровье, мир, радость и как можно больше хороших новостей.\n\nЖелаем, чтобы в Берлине у каждого из нас были люди, с которыми можно разделить и маленькие радости, и большие события.\n\nА мы постараемся, чтобы в новом году у нас было ещё больше поводов встретиться: вместе учиться, гулять, творить, знакомиться и просто хорошо проводить время.\n\nДо новых встреч в 2027 году! ❤️\n\nВаша команда HORIZONT\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","290","","https://drive.google.com/file/d/1O2-CqzL39A2vNWKeAEoMqGFILG2nW-EO/view","","","","",""]},{"n":5,"row":["7","1.1.2027","18:00:00","🌿 Ресурсні недільні зустрічі «Жити це життя»\n\nЗапрошуємо жінок розпочати новий рік із турботи про себе.\n\nНа зустрічі з психологом у теплій, дружній атмосфері без поспіху підіб’ємо підсумки минулого року, поговоримо про плани на 2027-й, адаптацію після переїзду й те, що допомагає відновлювати сили.\n\nА ще спробуємо прості творчі практики.\n\n📅 03.01.2027, неділя\n🕐 10:00\n📍 Moabit, 10559 Berlin\n🎟 Безкоштовно\n\n💬 Реєстрація та запитання – Тетяна\n🔗 Докладніше на сайті\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Можливості • Ідеї\n\nБерлін на долоні\nwww.myBERLIN.online\nКалендар заходів","HorizontHilfe","Запланировано","291","","https://drive.google.com/file/d/1y4L3oTABOdBkjv-i-sab12qejQoCqWxE/view","","","","",""]},{"n":6,"row":["12","04.01.2027","05:30:00","🌸 Приглашаем познакомиться с китайской метафизикой!\n\nВступительная лекция школы восточных учений Enoya\n\nВместе с аналитиком-прогнозистом Софией Пепениной поговорим о том, что представляет собой китайская метафизика, познакомимся с различными школами и направлениями.\n\nВ программе:\n• Фен-шуй и организация пространства\n• Ба-цзы и анализ жизненных потенциалов\n• Китайские прогнозы и коррекция\n• Основные школы и направления восточных учений\n\nЭто возможность познакомиться с новым для себя миром знаний, задать вопросы и понять, интересно ли вам дальнейшее обучение.\n\nТакже обсудим расписание будущих занятий и сформируем учебную группу.\n\n📅 10.01.2027, воскресенье\n⏰ 16:00–18:00\n📍 Raum für Beteiligung, Dominicusstraße 11, 10823 Berlin (Schöneberg)\n💶 Участие бесплатное в рамках проекта HORIZONT\n\n📝 Регистрация в личных сообщениях у Софии: @Tiantan13\n🔗 Подробнее на сайте\n\nБудем рады встрече! 🌸\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","297","","https://drive.google.com/file/d/1N8WJEvjSG70VrE_jsw56DQavBexa1J-R/view","","Календарь встреч HORIZONT’а","https://myberlin.online/calendar","Полистать канал о Берлине","https://t.me/myBerlin_online"]},{"n":7,"row":["2","12.1.2027","5:30:00","🤝 Не знаете, с чего начать знакомство с HORIZONT?\n\nУ нас не нужно быть членом организации или уже кого-то знать, чтобы впервые прийти на открытую встречу.\n\nВыбирайте то, что вам интересно: лекции о жизни в Германии, психологические встречи, прогулки по Берлину, творческие занятия для взрослых и детей.\n\nОдни приходят за новыми знаниями, другие – чтобы познакомиться с людьми, третьи – просто провести время в хорошей компании.\n\nВ нашем календаре можно посмотреть программу ближайших мероприятий и зарегистрироваться.\n\n📅 Календарь мероприятий HORIZONT\n\nПриглашайте друзей, делитесь календарём и приходите знакомиться! ❤️\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","286","","https://drive.google.com/file/d/1v4-S9SkejotSzHNOMK0bxt5u30WiIgSH/view","","","","",""]},{"n":8,"row":["9","15.01.2027","05:30:00","🌿 Олег Гадецкий в Берлине: «Внутренняя опора»\n\nКак не потерять себя, когда жизнь постоянно меняется? Как услышать собственные желания, принимать решения и при этом сохранять хорошие отношения с близкими?\n\n23 и 24 января приглашаем на двухдневный тренинг Олега Гадецкого. Будем говорить о взаимоотношениях и самореализации, работать с личными запросами и пробовать практические инструменты ценностно-ориентированной психологии.\n\n📅 Суббота, 23 января, 15:00–20:00\n📅 Воскресенье, 24 января, 10:00–19:00\n📍 VKU Forum Berlin, Invalidenstraße 91, 10115 Berlin\n\nУчастие платное. Тренинг на русском языке.\n\nПрограмма и регистрация\nВопросы – Дмитрий\nПодробнее на сайте\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","293","","https://drive.google.com/file/d/1c373w6C7_HkU8ARTEH_YUGvrQmv3dfSF/view","","","","",""]},{"n":9,"row":["10","19.01.2027","05:30:00","💻 В 2027 году продолжаем цифровые занятия!\n\nВ прошлом году мы впервые провели серию бесплатных занятий в рамках проекта Ich digital. Вместе разбирались со смартфонами, Telegram, ChatGPT и другими цифровыми инструментами. Всего наши занятия посетили 107 раз.\n\nТакой интерес убедил нас, что этим направлением стоит заниматься и дальше. Сейчас мы думаем над программой на 2027 год: хочется выбрать именно те темы, которые помогут вам в повседневной жизни.\n\nЧто было бы интереснее – научиться пользоваться искусственным интеллектом, лучше разобраться в Telegram или узнать, как защитить свои данные в интернете?\n\nСтавьте сердечко, если вы хотели бы продолжить занятия вместе с нами. ❤️ Как только определимся с программой, опубликуем даты в календаре мероприятий.\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","294","","https://drive.google.com/file/d/1zBdnr2jBvfYPKZRkVVvxCzbWOsgs6Onb/view","","","","",""]},{"n":10,"row":["11","26.01.2027","05:30:00","🤝 А что, если не только приходить на наши мероприятия, но и помогать их создавать?\n\nЗа каждой нашей встречей стоит работа людей: найти помещение, придумать программу, подготовить материалы, встретить гостей и сделать фотографии.\n\nДля этого необязательно становиться членом HORIZONT или выделять несколько часов каждую неделю. Можно помочь с одним мероприятием, поделиться своими знаниями на мастер-классе или взять на себя небольшую организационную задачу.\n\nНам интересно познакомиться с людьми, которые хотят участвовать в жизни Берлина не только как зрители.\n\nЕсть идея или желание попробовать себя в нашей команде? Напишите нам на horizont.hilfe@gmail.com. ❤️\n\n🌍 Integrationsplattform HORIZONT e.V.\nЛюди • Возможности • Идеи\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","HorizontHilfe","Запланировано","295","","https://drive.google.com/file/d/13xFS7HnE5TZQ5eBkocwxxNRva7fl0bAo/view","Обновить","","","",""]}]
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
        assert len(EXPECTED)==2 and len(ALL_ROWS)==9 and all(r['row'][4]=='HorizontHilfe' for r in ALL_ROWS)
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
            send_attempted=False
            deletion_attempted=False
            try:
                assert row[5]=='Запланировано' and row[6] and all(row[10:14]) and pairs==old_pairs and row[4]=='HorizontHilfe','not approved scheduled source'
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
                    print('ALREADY TWO ROWS',postid,old_id);successes.append((postid,old_id,old_id));continue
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
                assert payload.message==row[3] and sig(payload.entities)==old_sig and two_rows_match(payload,pairs),f'inline payload differs: text={payload.message==row[3]}, entities={sig(payload.entities)==old_sig}, markup={two_rows_match(payload,pairs)}'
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
                print('VERIFIED',postid,old_id,'->',new_id,'photo SHA',digest(old_bytes),'entities',len(entities),'date',d.isoformat())
                deletion_attempted=True
                res=await user(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[old_id]))
                q=await queue()
                assert positive_delete_ack(res,old_id) and not any(m.id==old_id for m in q),'old deletion acknowledgment or queue mismatch'
                new=[m for m in q if m.id==new_id]
                assert len(new)==1 and await newverify(new[0]) and len(sameposts(q))==1,'new not unique after removal'
                assert verify_row(sheet,n,row),'sheet row changed after Telegram verification; manual reconciliation'
                expected=list(row);expected[6]=str(new_id)
                updates=[{'range':f'G{n}','values':[[str(new_id)]]}]
                if not any(row[10:14]):
                    expected[10:14]=[v for pair in pairs for v in pair]
                    updates.append({'range':f'K{n}:N{n}','values':[expected[10:14]]})
                sheet.batch_update(updates,value_input_option='RAW')
                assert verify_row(sheet,n,expected),'table read-back mismatch'
                successes.append((postid,old_id,new_id))
                print('PASS',postid,old_id,new_id,d.isoformat(),'photo unchanged, exact entities, 2 buttons, sheet verified, 1 scheduled')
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
        if failed or len(successes)!=len(EXPECTED): raise RuntimeError('One or more approved rows not completed; see exact IDs, do not rerun without read-only reconciliation')
    finally:
        pending=None
        await inlinebot.disconnect()
        await user.disconnect()
asyncio.run(main())
