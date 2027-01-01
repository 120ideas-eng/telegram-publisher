"""Read-only verification of the user-requested expandable test message; never sends."""
import asyncio, os
from telethon import TelegramClient, types
from telethon.sessions import StringSession
async def main():
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        channel=await user.get_entity('germany_ukraina')
        assert isinstance(channel,types.Channel) and channel.broadcast and (channel.username or '').lower()=='germany_ukraina'
        msg=await user.get_messages(channel,ids=4552)
        assert msg and msg.id==4552
        print('READ-ONLY EXPANDABLE MESSAGE VERIFIED',msg.id,flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
