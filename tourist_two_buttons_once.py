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

EXPECTED=[{"n":2,"row":["1","25.12.2026","10:10:00","🏛️ Археологическое окно Шпандау\n\nЗнаете ли вы, что в крепости Шпандау можно увидеть остатки славянского укрепления, средневековой каменной стены и дворца эпохи Ренессанса?\n\nВ западной части цитадели есть Archäologisches Fenster – выставочный зал прямо над археологическими раскопками. Там же сохранились средневековые еврейские надгробия. А по одному билету можно посетить и другие музеи крепости.\n\n🕐 Пт–ср 10:00–17:00, чт 13:00–20:00.\n25 и 26.12.2026, 01.01.2027 – 10:00–17:00; 31.12.2026 – 10:00–14:00.\n📍 Am Juliusturm 64, 13599 Berlin\n💶 4,50 €, льготный 2,50 €\n🔗 Подробности | Часы и билеты | Праздничные часы\n\nСохраните себе это место для следующей прогулки по городу! ❤️\n\n✈️ @Берлинские экскурсии\n✈️ @Дайджест от Горизонт'а\n✈️ @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","332","","https://drive.google.com/file/d/1IyXvqlA7I5N9Jb8byKNp1He2qRY7WP1P/view","","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/971"],["Безопасный Новый год","https://myberlin.online/berlin-life/silvester-sicherheit"]]},{"n":3,"row":["3","01.01.2027","10:10:00","🥂 С Новым 2027 годом!\n\nВ Берлине столько интересного, что даже после многих лет жизни здесь можно свернуть за угол и обнаружить совершенно незнакомое место.\n\nЖелаем вам в новом году больше маленьких и больших путешествий, неожиданных открытий, красивых фотографий и людей, с которыми хочется разделить эти впечатления.\n\nДо встречи на новых маршрутах! ❤️\n\n🗺️ @Берлинские экскурсии\n🗺️ @Дайджест от Горизонт'а\n🗺️ @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","334","","https://drive.google.com/file/d/1N0I8gNALrG8F1Yy4u5P-YNrPd98FzQ5H/view","","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/662"],["3 января: Как найти в себе ресурс","https://myberlin.online/?event=H-20270103-0048"]]},{"n":4,"row":["2","08.01.2027","10:10:00","🦚 Начать 2027 год на Павлиньем острове\n\nВ Берлине есть остров, где можно гулять среди старых дубов, встретить павлинов и увидеть белоснежный замок с двумя башнями. Причём замок специально построили так, чтобы он напоминал старинные руины, хотя в 1794 году был совершенно новым.\n\nPfaueninsel – часть Всемирного наследия ЮНЕСКО. Попасть туда можно только на пароме, который ходит даже зимой.\n\n📅 В ноябре–феврале – ежедневно с 10:00 до 16:00 (кроме 1 января).\nПоследний рейс на остров – в 15:15.\n\n🎟 6 € (льготный – 5 €), семейный билет – 13 € (2 взрослых и до 4 детей).\n\n📍 Pfaueninselchaussee, 14109 Berlin. Остановка Pfaueninsel.\n\nЗимой замок можно увидеть снаружи, а вот для прогулки по острову достаточно тёплой одежды и удобной обуви.\n\nЧасы работы и билеты\n\nА вы уже бывали на Павлиньем острове? 👍 – да, 👀 – ещё нет.\n\n✈️ @Берлинские экскурсии\n✈️ @Дайджест от Горизонт'а\n✈️ @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","333","","https://drive.google.com/file/d/1kTy4BUGsRuy3z6K_SaNsUtWk1PeDzEu4/view","","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/2029"],["10 января: Тайны китайской метафизики","https://myberlin.online/?event=H-20270110-0049"]]},{"n":5,"row":["4","15.1.2027","10:10:00","🏛️ Музей, в котором можно заглянуть под кожу\n\nНа территории берлинской клиники Charité скрывается необычный музей истории медицины. Здесь можно увидеть историческую больничную палату, анатомические модели и коллекцию знаменитого врача Рудольфа Вирхова.\n\nПостоянная выставка рассказывает о трёх столетиях медицины: как изучали человеческое тело, ставили диагнозы и лечили пациентов.\n\nУчтите: среди экспонатов есть настоящие анатомические препараты. Музей не для самых впечатлительных.\n\n🕐 Вт, чт, пт, вс – 10:00–17:00; ср, сб – 10:00–19:00. Пн закрыто.\n🎟 10 €, льготный – 5 €.\n📍 Virchowweg 17, 10117 Berlin. Вход на территорию Charité со стороны Alexanderufer.\n\nПодробности и билеты | Постоянная выставка\n\nА вы бы пошли в такой музей? 👀\n\n🏛️ @Берлинские экскурсии\n🏛️ @Дайджест от Горизонт'а\n🏛️ @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","335","","https://drive.google.com/file/d/15_azxhxV_a_7EvuRjTuK-xz_ELbCdBd4/view","","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/2765"],["23 января: Как обрести внутреннюю опору","https://myberlin.online/?event=H-20270123-0042"]]},{"n":6,"row":["5","22.01.2027","10:10:00","🕰 Музей, в котором обычные вещи становятся экспонатами\n\nЧто общего у старых упаковок, бытовых приборов и посуды? В берлинском Museum der Dinge через обыденные предметы рассказывают историю дизайна и промышленного производства. Можно разглядывать знакомые вещи и сравнивать, как менялись их форма, материалы и назначение.\n\n📍 Leipziger Straße 54, 10117 Berlin\n📅 Четверг–понедельник, 12:00–19:00\n💶 Вход 6 €, льготный 4 €, до 18 лет включительно бесплатно.\n🔗 Часы и билеты\n\nСохраните это место для следующей прогулки! ❤️\n\n🕰 @Берлинские экскурсии\n🕰 @Дайджест от Горизонт'а\n🕰 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","336","","https://drive.google.com/file/d/1ywOZ7JCEjiqb9YDW3rBWW4DenAzxw4Pl/view","","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/1504"],["Блошиные рынки Берлина","https://myberlin.online/shopping/flohmarkt"]]},{"n":7,"row":["6","29.01.2027","10:10:00","🏛️ Маленькая античность напротив дворца Шарлоттенбург\n\nПредставьте, что за одну прогулку можно увидеть скульптуры Древней Греции и Рима, не выезжая из Берлина.\n\nВ Abguss-Sammlung Antiker Plastik хранится около 2 100 гипсовых копий античных скульптур. Их коллекция помогает рассмотреть произведения, оригиналы которых находятся в музеях разных стран. Это не просто выставка, а учебное собрание Свободного университета Берлина.\n\n📍 Schloßstraße 69b, 14059 Berlin\n🕐 Чт–вс 14:00–17:00.\n💶 Вход бесплатный.\n\nЧасы работы | О коллекции\n\nСохраните себе это место для прогулки по Шарлоттенбургу! ❤️\n\n🏛️ @Берлинские экскурсии\n🏛️ @Дайджест от Горизонт'а\n🏛️ @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","337","","https://drive.google.com/file/d/1nuh-ZFMCiczgqTr3DdQEpMljkviGzMQ9/view","Обновить","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/2225"],["Мэр Берлина: кто управляет городом","https://myberlin.online/berlin-life/berlin-regierender-buergermeister"]]},{"n":8,"row":["7","05.02.2027","10:10:00","🧹 Берлинская мастерская, где спасали людей\n\nРядом с Хакскими дворами находится маленький музей Otto Weidt, который легко не заметить, гуляя по Митте.\n\nВо время нацистского режима здесь производили щётки и мётлы. Владелец мастерской Отто Вайдт нанимал преимущественно незрячих и глухих еврейских работников и старался защитить их от преследований. В музее сохранились помещения мастерской, документы и личные истории.\n\n📍 Rosenthaler Straße 39, 10178 Berlin.\n🕐 Пн–пт 09:00–18:00, сб–вс 10:00–18:00.\n💶 Вход бесплатный.\n\nПосещение музея\n\nМесто небольшое, но история, которую оно хранит, надолго остаётся в памяти.\n\n🧹 @Берлинские экскурсии\n🧹 @Дайджест от Горизонт'а\n🧹 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","338","","https://drive.google.com/file/d/1ZMomrlIwCaRqzkvrM5oAkzpAk_EUJCcw/view","Обновить","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/1462"],["Почему опасен Гёрлицер-парк","https://myberlin.online/berlin-life/gorlitzer-park"]]},{"n":9,"row":["8","12.02.2027","10:10:00","🏰 Дворец в Берлине, который пережил три эпохи\n\nВ Панкове стоит Schloss Schönhausen. Здесь более полувека проводила лето прусская королева Елизавета Кристина. Позднее дворец использовался нацистскими властями для хранения конфискованных произведений искусства, а затем стал резиденцией президента ГДР.\n\nВнутри можно увидеть как интерьеры эпохи рококо, так и рабочий кабинет Вильгельма Пика. Два совершенно разных мира под одной крышей.\n\n📍 Tschaikowskistraße 1, 13156 Berlin-Pankow.\n🕐 В феврале – сб и вс, 10:00–16:00; посещение с экскурсией на немецком.\n🎟 9 €, льготный 6 €, семейный 19 €.\n\nЧасы работы и билеты\n\nСохраните идею для выходных! ❤️\n\n🏰 @Берлинские экскурсии\n🏰 @Дайджест от Горизонт'а\n🏰 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","339","","https://drive.google.com/file/d/1PYZUYksMSOJMYkRdxhrWHo-87bL65rw2/view","Обновить","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/2203"],["Бремен: город с живой историей","https://myberlin.online/germany-life/bremen"]]},{"n":10,"row":["9","19.02.2027","10:10:00","🌿 Кёрнерпарк: маленький уголок барокко в Нойкёльне\n\nСреди жилых домов Нойкёльна спрятался парк с балюстрадами, широкими лестницами и старинной оранжереей. В ней с 1983 года работает галерея современного искусства.\n\nДо 24 февраля здесь можно увидеть необычную выставку «Положение женщины в семье и обществе». В её основе – инсталляция трёх берлинских художниц 1973 года, которую тогда подвергли цензуре. Сегодня её сохранившиеся части вновь показаны вместе с работами современных художниц.\n\n📍 Schierker Straße 8, 12051 Berlin\n🕐 Ежедневно 10:00–20:00\n💶 Вход свободный\n\nПодробнее о выставке\n\nЗагляните в галерею до 24 февраля, а потом прогуляйтесь по парку. ❤️\n\n🌿 @Берлинские экскурсии\n🌿 @Дайджест от Горизонт'а\n🌿 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","340","","https://drive.google.com/file/d/1fvhrmZ-_AzOgiUrVib_gEoPzVNuUIpne/view","Обновить","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/2205"],["Берлинские парки и сады","https://myberlin.online/berlin-life/gardens"]]},{"n":11,"row":["10","26.02.2027","10:10:00","🎼 Где в Берлине музыка встречалась с банковским делом?\n\nВ двух шагах от Жандарменмаркта находится Mendelssohn-Remise – бывший кассовый зал одного из крупнейших частных банков Берлина.\n\nКогда-то сюда приходили Александр фон Гумбольдт, Клара Шуман и композитор Феликс Мендельсон. Сегодня здесь рассказывают историю семьи Мендельсонов, её банковского дела, музыки и меценатства. Можно послушать произведения Феликса и его сестры Фанни. В музее есть и тексты на русском языке.\n\n📍 Jägerstraße 51, 10117 Berlin\n🕐 Ежедневно 12:00–18:00 (в дни мероприятий возможны изменения)\n💶 Вход свободный, приветствуются пожертвования.\n\nВыставка и часы работы\n\nА вы знали, что у знаменитого композитора была такая необычная семейная история? ❤️\n\n🎼 @Берлинские экскурсии\n🎼 @Дайджест от Горизонт'а\n🎼 @Теперь я живу в Берлине\n\nБерлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий","BerlinTour","Запланировано","341","","https://drive.google.com/file/d/1oRQfv5ryVYXE8if_WuedFdmJHIgGfTSM/view","Обновить","","","",""],"pairs":[["Ещё немного о Берлине","https://t.me/myBerlin_online/5"],["Мифы о немцах","https://myberlin.online/germany-life/germans-stereotypes"]]}]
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
        assert len(EXPECTED)==10 and all(r['row'][4]=='BerlinTour' and not any(r['row'][10:14]) for r in EXPECTED)
        assert len({r['pairs'][0][1] for r in EXPECTED})==10 and len({r['pairs'][1][1] for r in EXPECTED})==10
        await user.connect()
        user.flood_sleep_threshold=0
        assert await user.is_user_authorized(), 'user session unauthorized'
        targets={}
        for channel in ('BerlinTour',):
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
        sheets={'BerlinTour':workbook.get_worksheet_by_id(840005)}
        assert sheets['BerlinTour'].title=='5. Туристический'
        assert all(sheet.row_values(1)[10:14]==['Текст кнопки','Ссылка кнопки','Текст кнопки 2','Ссылка кнопки 2'] for sheet in sheets.values())
        personal=await user.get_entity('myBerlin_online')
        assert isinstance(personal,types.Channel) and personal.username.lower()=='myberlin_online'
        mids=[int(r['pairs'][0][1].rsplit('/',1)[1]) for r in EXPECTED]
        pubs=await user.get_messages(personal,ids=mids)
        assert {m.id for m in pubs if isinstance(m,types.Message) and m.post}==set(mids),'personal link missing'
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
                assert row[5]=='Запланировано' and row[6] and not any(row[10:14]) and row[4]=='BerlinTour' and pairs[0][0]=='Ещё немного о Берлине', 'not approved scheduled source'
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
