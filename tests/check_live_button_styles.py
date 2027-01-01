"""One-time owner-authorized removal of an incorrect button from published post."""
import asyncio, os, sys
sys.path.insert(0,'.')
from inline_buttons import bot_settings
from telethon import TelegramClient, types, functions
from telethon.sessions import StringSession
async def main():
    async with TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH']) as user:
        peer=await user.get_input_entity('saldo_de')
        candidates=[]
        async for msg in user.iter_messages(peer,limit=15):
            body=(msg.message or '').lower()
            labels=[b.text for row in getattr(msg.reply_markup,'rows',[]) for b in row.buttons]
            if 'деньги гранта' in body and ('анbest-p'.lower() in body or 'anbest-p' in body or 'zuwendungsbescheid' in body) and 'Полистать канал о налогах' in labels:
                candidates.append(msg)
        print('MATCH COUNT',len(candidates),flush=True)
        assert len(candidates)==1,'Expected one matching published post; no edit'
        m=candidates[0]
        print('MATCHED PUBLISHED ID',m.id,flush=True)
        assert isinstance(m.reply_markup,types.ReplyInlineMarkup)
        before=m.message
        photo=getattr(m.photo,'id',None)
        entities=str(m.entities)
        bad='Как HORIZONT ведёт отчёты'
        keep='Полистать канал о налогах'
        flat=[b for row in m.reply_markup.rows for b in row.buttons]
        assert [b.text for b in flat] in [[bad,keep],[keep]], 'Unexpected buttons; no edit'
        rows=[types.KeyboardButtonRow(buttons=[b for b in row.buttons if b.text!=bad]) for row in m.reply_markup.rows]
        rows=[r for r in rows if r.buttons]
        expected=str(types.ReplyInlineMarkup(rows=rows))
        if any(b.text==bad for b in flat):
            token,name=bot_settings()
            bot=TelegramClient(StringSession(),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
            await bot.start(bot_token=token)
            try:
                me=await bot.get_me()
                assert m.via_bot_id==me.id,'Different inline bot'
                bot_peer=await bot.get_input_entity('saldo_de')
                await bot(functions.messages.EditMessageRequest(peer=bot_peer,id=m.id,reply_markup=types.ReplyInlineMarkup(rows=rows)))
            finally:
                await bot.disconnect()
        n=await user.get_messages(peer,ids=m.id)
        assert n.message==before and getattr(n.photo,'id',None)==photo and str(n.entities)==entities and str(n.reply_markup)==expected
        print('PUBLISHED BUTTON REMOVED VERIFIED',m.id,'; TEXT PHOTO ENTITIES SECOND BUTTON UNCHANGED',flush=True)
asyncio.run(main())
