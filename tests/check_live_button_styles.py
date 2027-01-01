"""One explicitly requested live quiz demonstration. Only the test channel; no deletion."""
import asyncio, json, os, sys
sys.path.insert(0,'.')
from telethon import TelegramClient, types
from telethon.sessions import StringSession
from inline_buttons import bot_settings
CHANNEL='germany_ukraina'
QUESTION="Светлана – индивидуальный предприниматель. Она перечислила 500 € со своего предпринимательского банковского счёта на счёт PayPal Business. Как классифицировать эту операцию?"
OPTIONS=['Betriebsausgabe','Betriebseinnahme','Geldtransit']
EXPLANATION="Перевод между счетами одного предприятия не влияет на прибыль.\nBetriebsausgabe – расход; Betriebseinnahme – доход.\nGeldtransit – перемещение средств между собственными счетами."
EXPLANATION_HTML=EXPLANATION.replace('Betriebsausgabe','<i>Betriebsausgabe</i>').replace('Betriebseinnahme','<i>Betriebseinnahme</i>').replace('Geldtransit','<i>Geldtransit</i>')
def bot_call(token):
    import requests
    try:
        res=requests.post('https://api.telegram.org/bot'+token+'/sendPoll',
            data={'chat_id':'@'+CHANNEL,'question':QUESTION,'options':json.dumps([{'text':v} for v in OPTIONS]),'type':'quiz','is_anonymous':'true','correct_option_ids':json.dumps([2]),'explanation':EXPLANATION_HTML,'explanation_parse_mode':'HTML','disable_notification':'true','allows_multiple_answers':'false','shuffle_options':'true'},timeout=25)
        body=res.json()
        if body.get('ok'): return body['result']
        print('POLL REJECTED code',body.get('error_code'),flush=True)
    except Exception as exc:
        print('POLL TRANSPORT STOP',type(exc).__name__,'no retry',flush=True)
    return None
async def main():
    assert len(QUESTION)<=300 and len(EXPLANATION)<=200 and EXPLANATION.count('\n')<=2
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        for msg in await user.get_messages(peer,limit=80):
            if isinstance(msg.media,types.MessageMediaPoll):
                q=msg.media.poll.question
                if QUESTION==(q if isinstance(q,str) else q.text):
                    print('ALREADY EXISTS',msg.id,flush=True)
                    return
        result=bot_call(token)
        assert result and result['poll']['type']=='quiz'
        assert result['poll'].get('correct_option_ids')==[2]
        assert result['poll'].get('explanation')==EXPLANATION
        msg=await user.get_messages(peer,ids=result['message_id'])
        assert isinstance(msg.media,types.MessageMediaPoll) and msg.media.poll.quiz
        assert len(msg.media.poll.answers)==3
        print('TEST QUIZ VERIFIED',msg.id,'explanation chars',len(EXPLANATION),'one correct option; three choices',flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
