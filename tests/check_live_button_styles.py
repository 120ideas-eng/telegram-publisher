"""One-time owner-approved January alternate-channel schedule reconciliation. Preserve original messages."""
import asyncio, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from telethon import TelegramClient, functions
from telethon.sessions import StringSession
def dt(m,d,h=5,minute=20):
    return datetime(2027,m,d,h,minute,tzinfo=ZoneInfo('Europe/Berlin')).astimezone(timezone.utc)
MOVES=[
 ('nalogi_de',516,dt(1,2),dt(2,3,5,10),'Ремонт в декабре'),
 ('saldo_de',541,dt(1,3),dt(2,4,5,10),'один чек на рабочие'),
 ('saldo_de',544,dt(1,6),dt(2,6,5,10),'Перевели 500 €'),
 ('saldo_de',543,dt(1,5),dt(1,6),'Вы отправили клиенту счёт')
]
async def queue(user,peer):
    return (await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
def signature(m):
    return (m.message,str(m.entities),getattr(m.photo,'id',None),str(m.reply_markup),m.via_bot_id)
async def main():
    async with TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH']) as user:
        peers={c:await user.get_input_entity(c) for c in set(x[0] for x in MOVES)}
        for c,ident,start,end,needle in MOVES:
            q=await queue(user,peers[c]); a=next((x for x in q if x.id==ident),None)
            assert a and needle.lower() in (a.message or '').lower() and a.date in [start,end],f'Original/date mismatch: {c} {ident}'
            conflicts=[m.id for m in q if m.date==end and m.id!=ident]
            assert not conflicts or (ident==543 and conflicts==[544]),f'Target busy {c} {ident}'
        for c,ident,start,end,needle in MOVES:
            peer=peers[c]; q=await queue(user,peer); a=next(x for x in q if x.id==ident)
            before=signature(a)
            if a.date!=end:
                assert a.date==start and not any(m.date==end and m.id!=ident for m in q)
                await user(functions.messages.EditMessageRequest(peer=peer,id=ident,schedule_date=end))
            b=next(x for x in await queue(user,peer) if x.id==ident)
            print('DIFF',c,ident,b.date.isoformat(),[x==y for x,y in zip(signature(b),before)],'BUTTONS',[[getattr(k,'text','') for k in row.buttons] for row in getattr(b.reply_markup,'rows',[])],flush=True)
            assert b.date==end and b.message==before[0],f'Verification failed {c} {ident}'
            print('MOVE VERIFIED',c,ident,b.date.isoformat(),flush=True)
asyncio.run(main())
