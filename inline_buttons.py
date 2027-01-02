"""Opt-in inline URL buttons for new scheduled posts only."""
from urllib.parse import urlsplit

BUTTON_KEYS = ('Текст кнопки','Ссылка кнопки','Текст кнопки 2','Ссылка кнопки 2')

def url_sig(value):
    if not isinstance(value, str) or not value or any(ord(c) <= 32 or c.isspace() for c in value):
        return None
    try:
        p = urlsplit(value)
        scheme, host, port = p.scheme.lower(), p.hostname, p.port
        if scheme not in ('http','https') or not host or p.username is not None or p.password is not None:
            return None
        return scheme, host.lower(), port if port is not None else (443 if scheme=='https' else 80), p.path or '/', p.query, p.fragment
    except (ValueError, UnicodeError):
        return None

def has_config(row):
    return any(str(row.get(k,'') or '').strip() for k in BUTTON_KEYS)

def button_config(row):
    l,u,l2,u2 = (str(row.get(k,'') or '').strip() for k in BUTTON_KEYS)
    if bool(l) != bool(u) or bool(l2) != bool(u2) or (l2 and not l):
        raise ValueError('Incomplete button pair')
    pairs = tuple((a,b) for a,b in ((l,u),(l2,u2)) if a)
    if any(not url_sig(b) or len(a)>142 or any(ord(c)<32 for c in a) for a,b in pairs):
        raise ValueError('Invalid button label or URL')
    if len(set((a,url_sig(b)) for a,b in pairs)) != len(pairs):
        raise ValueError('Duplicate buttons')
    return pairs

def has_markup(message):
    return getattr(message,'reply_markup',None) is not None

def button_style(url, *, danger=False):
    """Only explicit danger; calendar before the remaining own-site URLs."""
    if danger:
        return 'danger'
    parts = urlsplit(url)
    host = (parts.hostname or '').lower()
    if host in ('myberlin.online', 'www.myberlin.online'):
        path = parts.path.rstrip('/').lower()
        if path == '/calendar' or path.startswith('/calendar/'):
            return 'success'
        return 'primary'
    return None


def style_name(button):
    style = getattr(button, 'style', None)
    if style is None:
        return None
    if getattr(style, 'bg_danger', False):
        return 'danger'
    if getattr(style, 'bg_success', False):
        return 'success'
    if getattr(style, 'bg_primary', False):
        return 'primary'
    return None


def styled_markup(pairs, *, danger_indices=()):
    """Pass native TL markup, not an emoji or fabricated color."""
    from telethon import Button, types
    rows = []
    for i, (label, url) in enumerate(pairs):
        button = Button.url(label, url)
        wanted = button_style(url, danger=i in danger_indices)
        if wanted:
            fields = {'primary':'bg_primary','success':'bg_success','danger':'bg_danger'}
            style_cls = getattr(types, 'KeyboardButtonStyle', None)
            if style_cls is None or not hasattr(button, 'style'):
                raise RuntimeError('Pinned Telegram client does not support native button styles')
            button.style = style_cls(**{fields[wanted]: True})
            if style_name(button) != wanted:
                raise RuntimeError('Native button style not applied')
        rows.append(types.KeyboardButtonRow(buttons=[button]))
    return types.ReplyInlineMarkup(rows=rows)


def markup_matches(message,pairs, *, check_style=False, danger_indices=()):
    if not pairs:
        return True
    markup = getattr(message,'reply_markup',None)
    rows = getattr(markup,'rows',None) or []
    if len(rows) != len(pairs) or any(len(getattr(row, 'buttons', None) or []) != 1 for row in rows):
        return False
    buttons = [row.buttons[0] for row in rows]
    for i, (btn,(label,url)) in enumerate(zip(buttons,pairs)):
        payload = getattr(btn,'type',None)
        actual = getattr(btn,'url',None) or getattr(payload,'url',None)
        if getattr(btn,'text',None) != label or url_sig(actual) != url_sig(url):
            return False
        if check_style and style_name(btn) != button_style(url, danger=i in danger_indices):
            return False
    return True

def uses_spoiler(entities):
    """Spoiler quizzes explicitly require bot attribution without buttons."""
    return any(type(item).__name__ == 'MessageEntitySpoiler' for item in (entities or ()))


def bot_settings():
    import os
    token = os.environ.get('PUBLISHER_INLINE_BOT_TOKEN','').strip()
    name = os.environ.get('PUBLISHER_INLINE_BOT_USERNAME','').strip().lstrip('@').lower()
    if not token or not name or name == 'publisher_button_test_bot':
        raise ValueError('Production inline bot not configured')
    return token,name

async def send_inline_photo(user,channel,content,photo,target,entities,pairs,validate,entity_signature, *, danger_indices=()):
    """No direct user markup edits, no replacement, never falls back to plain send."""
    import asyncio,os,uuid
    from telethon import TelegramClient,Button,events,functions,types
    from telethon.sessions import StringSession
    token,name=bot_settings()
    bot=TelegramClient(StringSession(),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    nonce='publisher-'+uuid.uuid4().hex
    try:
        bot.flood_sleep_threshold=0
        await bot.start(bot_token=token)
        bot_me=await bot.get_me()
        if (bot_me.username or '').lower()!=name or not bot_me.bot:
            raise RuntimeError('Production bot identity mismatch')
        me=await user.get_me()
        layout=styled_markup(pairs,danger_indices=danger_indices) if pairs else None
        @bot.on(events.InlineQuery)
        async def answer(event):
            if event.sender_id!=me.id or event.text!=nonce:
                return
            photo.seek(0)
            result=await event.builder.photo(photo,id=nonce,text=content,parse_mode=None,buttons=layout)
            result.send_message.entities=list(entities or [])
            await event.answer([result],cache_time=0,private=True)
        results=await asyncio.wait_for(user(functions.messages.GetInlineBotResultsRequest(bot=await user.get_input_entity(name),peer=channel,query=nonce,offset='')),timeout=60)
        if len(results.results)!=1:
            raise RuntimeError('Unexpected inline result count')
        selected=results.results[0]
        if selected.id!=nonce or not getattr(selected,'photo',None):
            raise RuntimeError('Inline photo result missing')
        payload=selected.send_message
        text_ok = payload.message == content
        entities_ok = entity_signature(payload.entities) == entity_signature(entities)
        labels_ok = markup_matches(payload,pairs) and (bool(pairs) or not has_markup(payload))
        styles_ok = markup_matches(payload,pairs,check_style=True,danger_indices=danger_indices)
        if not (text_ok and entities_ok and labels_ok and styles_ok):
            rows = getattr(getattr(payload, 'reply_markup', None), 'rows', None) or []
            print('INLINE VALIDATION:', 'text=', text_ok, 'entities=', entities_ok, 'labels/URLs=', labels_ok, 'styles=', styles_ok, 'row sizes=', [len(row.buttons) for row in rows], 'actual styles=', [style_name(b) for row in rows for b in row.buttons], 'expected=', [button_style(url,danger=i in danger_indices) for i,(_,url) in enumerate(pairs)])
            raise RuntimeError('Inline content differs before send')
        if not validate():
            raise RuntimeError('Row/format/time changed before inline send')
        response=await user(functions.messages.SendInlineBotResultRequest(peer=channel,query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=target))
        updates=list(getattr(response,'updates',[]) or [])
        if getattr(response,'update',None) is not None:
            updates.append(response.update)
        messages=[u.message for u in updates if isinstance(u,types.UpdateNewScheduledMessage)]
        if len(messages)!=1:
            raise RuntimeError('Scheduled ID not confirmed in send acknowledgment')
        msg=messages[0]
        if (not markup_matches(msg,pairs,check_style=True,danger_indices=danger_indices)
                or (not pairs and has_markup(msg)) or getattr(msg,'via_bot_id',None)!=bot_me.id):
            raise RuntimeError('Scheduled buttons or bot attribution differ')
        if getattr(getattr(msg,'photo',None),'id',None)!=selected.photo.id:
            raise RuntimeError('Scheduled photo ID differs')
        return msg
    finally:
        await bot.disconnect()
