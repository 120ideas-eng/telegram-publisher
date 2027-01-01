"""One-time owner-approved native queue replacement: nalogi_de, 3 January, 05:20–05:22 Berlin."""
import asyncio, io, os, sys, json, uuid, subprocess, html
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'.')
from telethon import TelegramClient, types, functions, utils, events
from telethon.sessions import StringSession
from inline_buttons import bot_settings

CHANNEL='nalogi_de'
OLD=517
MOVED=datetime(2027,2,1,5,10,tzinfo=ZoneInfo('Europe/Berlin')).astimezone(timezone.utc)
DATE=datetime(2027,1,3,5,20,tzinfo=ZoneInfo('Europe/Berlin')).astimezone(timezone.utc)
Q=[
  [
    "В 2026 году Марина работала по трудовому договору и получала зарплату. Во время болезни она также получила 900 € Krankengeld от медицинской страховой кассы. Обязана ли она подавать налоговую декларацию за 2026 год?",
    [
      "Нет, Krankengeld не облагается налогом.",
      "Да, поскольку Krankengeld превышает 410 €.",
      "Нет, если работодателем уже удержан налог."
    ],
    "✅ Да, поскольку Krankengeld превышает 410 €.",
    "Krankengeld не облагается налогом, но учитывается при определении налоговой ставки. При получении таких выплат свыше 410 € за год возникает обязанность подать декларацию.",
    [
      [
        "Krankengeld",
        "пособие по болезни"
      ],
      [
        "Progressionsvorbehalt",
        "учёт необлагаемых доходов при расчёте налоговой ставки"
      ]
    ],
    [
      [
        "§ 32b EStG",
        "https://www.gesetze-im-internet.de/estg/__32b.html"
      ],
      [
        "§ 46 EStG",
        "https://www.gesetze-im-internet.de/estg/__46.html"
      ]
    ]
  ],
  [
    "В 2026 году Марина работала по трудовому договору и получала зарплату. Во время болезни она получила ещё 900 € Krankengeld. Как эта выплата повлияет на её подоходный налог?",
    [
      "900 € облагаются налогом как зарплата.",
      "900 € не облагаются налогом, но могут повысить налоговую ставку на зарплату.",
      "900 € никак не влияют на расчёт налога."
    ],
    "✅ 900 € не облагаются налогом, но могут повысить налоговую ставку на зарплату.",
    "Krankengeld не входит в облагаемый доход. Однако Finanzamt учитывает его при определении налоговой ставки для остального облагаемого дохода.",
    [
      [
        "Steuersatz",
        "налоговая ставка"
      ],
      [
        "Progressionsvorbehalt",
        "учёт необлагаемых доходов при расчёте налоговой ставки"
      ]
    ],
    [
      [
        "§ 32b EStG",
        "https://www.gesetze-im-internet.de/estg/__32b.html"
      ]
    ]
  ],
  [
    "В 2026 году Марина работала по трудовому договору, получала зарплату, а во время болезни – 900 € Krankengeld. Она подаёт налоговую декларацию самостоятельно, без Steuerberater. До какого числа ей необходимо подать декларацию за 2026 год?",
    [
      "30 июня 2027 г.",
      "31 июля 2027 г.",
      "2 августа 2027 г."
    ],
    "✅ 2 августа 2027 г.",
    "31 июля 2027 года приходится на субботу, поэтому срок переносится на понедельник, 2 августа.",
    [
      [
        "Steuererklärung",
        "налоговая декларация"
      ],
      [
        "Abgabefrist",
        "срок подачи"
      ]
    ],
    [
      [
        "§ 149 AO",
        "https://www.gesetze-im-internet.de/ao_1977/__149.html"
      ],
      [
        "§ 108 AO",
        "https://www.gesetze-im-internet.de/ao_1977/__108.html"
      ]
    ]
  ]
]
def cover(n):
    try:
        from PIL import Image,ImageDraw,ImageFont
    except ImportError:
        subprocess.run([sys.executable,'-m','pip','install','Pillow','--quiet'],check=True)
        from PIL import Image,ImageDraw,ImageFont
    im=Image.new('RGB',(1500,1500),'#fffaf0'); draw=ImageDraw.Draw(im)
    gold='#29251d'
    draw.text((120,100),'?',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',300),fill='#f7c137')
    draw.text((1120,920),'?',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',300),fill='#f7c137')
    regular='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    def center(text,y,font): draw.text((750,y),text,font=font,fill=gold,anchor='mm')
    center('ВИКТОРИНА',420,ImageFont.truetype(regular,104))
    center(f'Вопрос № {n}',595,ImageFont.truetype(bold,132))
    center('https://t.me/nalogi_de',1300,ImageFont.truetype(regular,62))
    center('www.myBERLIN.online',1390,ImageFont.truetype(regular,62))
    f=io.BytesIO(); im.save(f,'PNG'); f.seek(0); f.name=f'quiz-{n}.png'; return f
def richness(item, fid):
    question,options,answer,explanation,gloss,sources=item
    q=html.escape(question)
    options=''.join('<li>'+html.escape(o)+'</li>' for o in options)
    glossary='<br>'.join('<i>'+html.escape(k)+'</i> – '+html.escape(v) for k,v in gloss)
    refs=', '.join('<a href="'+html.escape(url,quote=True)+'">'+html.escape(label)+'</a>' for label,url in sources)
    body='<img src="tg://photo?id=cover"><p>'+q+'</p><ul>'+options+'</ul><details><summary>Нажми, чтобы раскрыть ответ</summary><p><b>'+html.escape(answer)+'</b></p><p>'+explanation+'</p><p>'+glossary+'</p><p>Источник: '+refs+'</p></details>'
    return {'html':body,'media':[{'id':'cover','media':{'type':'photo','media':fid}}]}
def bot_call(token,method,data):
    import requests
    try:
        res=requests.post('https://api.telegram.org/bot'+token+'/'+method,data=data,timeout=25)
        body=res.json()
        if body.get('ok'): return body['result']
        print('BOT API error',method,res.status_code,body.get('error_code'),str(body.get('description',''))[:180],flush=True)
        return None
    except Exception as exc:
        print('BOT API transport',type(exc).__name__,flush=True)
        return None
async def queue(user,peer):
    return (await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
def rich_ok(msg, question, bot_id):
    rich=getattr(msg,'rich_message',None)
    return rich is not None and question in str(rich) and 'PageBlockPhoto' in str(rich) and 'PageBlockDetails' in str(rich) and msg.via_bot_id==bot_id
async def main():
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    api_id=int(os.environ['TELEGRAM_API_ID']); api_hash=os.environ['TELEGRAM_API_HASH']
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),api_id,api_hash)
    bot=TelegramClient(StringSession(),api_id,api_hash)
    new=[]
    staging=[]
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        assert datetime.now(timezone.utc)<DATE
        before=await queue(user,peer)
        old=next((m for m in before if m.id==OLD),None)
        assert old and old.date==DATE and 'Воскресный кейс' in (old.message or '') and '900 €' in (old.message or ''),'Old scheduled post not exact'
        assert not any(any(item[0] in str(m) for item in Q) for m in before),'Quiz already present'
        assert not any(m.id!=OLD and DATE<=m.date<=DATE.replace(minute=22) for m in before),'Existing time collision'
        assert not any(m.id!=OLD and m.date==MOVED for m in before),'February date occupied'
        print('ORIGINAL VERIFIED',OLD,old.date.isoformat(),flush=True)
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        assert bot_me.bot and bot_me.username.lower()==name
        me=await user.get_me()
        # Upload media only; no message is sent. Telegram allows uploaded media to be used by inline rich result.
        test_channel='@germany_ukraina'
        bot_peer=await bot.get_input_entity(test_channel)
        assert isinstance(bot_peer,types.InputPeerChannel),'Bot could not resolve test channel'
        payload={}
        for i,item in enumerate(Q,1):
            import requests
            image=cover(i)
            response=await asyncio.to_thread(requests.post,'https://api.telegram.org/bot'+token+'/sendPhoto',data={'chat_id':test_channel,'disable_notification':'true','caption':f'Техническая загрузка обложки викторины {i}'},files={'photo':(image.name,image,'image/png')},timeout=30)
            body=response.json()
            if not body.get('ok'):raise RuntimeError('TEST MEDIA upload '+str(body.get('description',''))[:160])
            staged=body['result']; staging.append(staged['message_id'])
            fid=staged['photo'][-1]['file_id']
            assert fid,'No bot file ID'
            nonce='rich-quiz-'+uuid.uuid4().hex
            payload[nonce]=(i,richness(item,fid))
            print('COVER UPLOADED',i,flush=True)
        @bot.on(events.InlineQuery)
        async def answer(event):
            if event.sender_id!=me.id or event.text not in payload:return
            i,rich=payload[event.text]
            result={'type':'article','id':event.text,'title':f'Вопрос № {i}','input_message_content':{'rich_message':rich}}
            answer_id=str(event.query.query_id & ((1<<64)-1))
            status=await asyncio.to_thread(bot_call,token,'answerInlineQuery',{'inline_query_id':answer_id,'results':json.dumps([result],ensure_ascii=False),'cache_time':0,'is_personal':'true'})
            if status:print('INLINE ANSWER OK',i,flush=True)
        for nonce,(i,rich) in payload.items():
            results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=await user.get_input_entity(name),peer=peer,query=nonce,offset='')),timeout=65)
            assert len(results.results)==1 and results.results[0].id==nonce
            msg=results.results[0].send_message
            assert 'rich' in type(msg).__name__.lower() or getattr(msg,'rich_message',None)
            target=DATE.replace(minute=19+i)
            ack=await user(functions.messages.SendInlineBotResultRequest(peer=peer,query_id=results.query_id,id=nonce,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=target,silent=True))
            messages=[u.message for u in getattr(ack,'updates',[]) if isinstance(u,types.UpdateNewScheduledMessage)]
            assert len(messages)==1
            new.append(messages[0].id)
            stored=next(m for m in await queue(user,peer) if m.id==new[-1])
            assert stored.date==target and rich_ok(stored,Q[i-1][0],bot_me.id), 'Rich photo/details not verified'
            print('QUIZ VERIFIED',i,stored.id,stored.date.isoformat(),flush=True)
        final=await queue(user,peer)
        assert len(new)==3 and all(any(m.id==ident for m in final) for ident in new)
        # Three new posts verified before removing the one expressly replaced.
        await user(functions.messages.EditMessageRequest(peer=peer,id=OLD,schedule_date=MOVED))
        final=await queue(user,peer)
        relocated=next((m for m in final if m.id==OLD),None)
        assert relocated and relocated.date==MOVED and relocated.message==old.message,'Original move not verified'
        print('ORIGINAL RESCHEDULED',OLD,relocated.date.isoformat(),flush=True)
        assert all(any(m.id==ident for m in final) for ident in new)
        assert len([m for m in final if DATE<=m.date<=DATE.replace(minute=22)])==3
        print('THREE QUIZZES QUEUE VERIFIED',new,flush=True)
    except Exception as exc:
        print('QUIZ QUEUE ERROR',type(exc).__name__,str(exc)[:220],flush=True)
        if new:
            current=await queue(user,peer)
            if any(m.id==OLD and m.date==DATE for m in current):
                await user(functions.messages.DeleteScheduledMessagesRequest(peer=peer,id=new))
                print('Roll back new posts; original retained',flush=True)
        raise
    finally:
        for mid in staging:
            if await asyncio.to_thread(bot_call,token,'deleteMessage',{'chat_id':'@germany_ukraina','message_id':mid}):print('STAGING CLEANED',mid,flush=True)
        await bot.disconnect()
        await user.disconnect()
asyncio.run(main())
