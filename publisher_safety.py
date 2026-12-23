"""Read-only Telegram reconciliation and dynamic account caption limits."""
from datetime import datetime, timedelta


def parse_schedule(date, time, tz=None):
    value = f"{date} {time}".strip()
    for fmt in ("%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M"):
        try:
            result = datetime.strptime(value, fmt)
            return result.replace(tzinfo=tz) if tz is not None else result
        except ValueError:
            pass
    raise ValueError("Invalid date/time")


def caption_length(text):
    # Telegram's config documents UTF-8 length. TDLib utf8_length counts
    # Unicode characters, not bytes; entities still use UTF-16 offsets.
    text.encode('utf-8', errors='strict')
    return len(text)


def caption_limit(telegram):
    """Use account-specific config; fail conservatively if unavailable."""
    try:
        from telethon.tl.functions.help import GetAppConfigRequest
        from telethon.tl.types import JsonObject, JsonNumber
        premium = bool(getattr(telegram.get_me(), 'premium', False))
        response = telegram(GetAppConfigRequest(hash=0))
        config = response.config
        if not isinstance(config, JsonObject):
            raise ValueError('missing config')
        key = 'caption_length_limit_premium' if premium else 'caption_length_limit_default'
        values = [item.value.value for item in config.value
                  if item.key == key and isinstance(item.value, JsonNumber)]
        if len(values) != 1 or not 1 <= values[0] <= 100000 or int(values[0]) != values[0]:
            raise ValueError('invalid config value')
        limit = int(values[0])
        print(f'CAPTION CONFIG: premium={premium}, limit={limit}, Unicode characters')
        return limit
    except Exception as exc:
        if flood_seconds(exc) is not None:
            raise
        print(f'CAPTION CONFIG: unavailable ({type(exc).__name__}); conservative limit=1024')
        return 1024


def flood_seconds(exc):
    # Lazy import so existing entry-point mocks remain usable.
    try:
        from telethon.errors import FloodWaitError
    except ImportError:
        return None
    if isinstance(exc, FloodWaitError):
        return max(0, int(exc.seconds))
    return None


def exact_matches(messages, text, target, photo_required, formatting_matches, desired, *, scheduled=True):
    """Exact channel history is supplied by caller; no match by text alone."""
    result = []
    for m in messages:
        if getattr(m, 'message', None) != text or not getattr(m, 'date', None):
            continue
        if scheduled:
            if m.date != target:
                continue
        else:
            # Telegram marks outgoing messages released from the schedule queue.
            # A wide bounded window handles delivery delays without assuming
            # that an unrelated manual post is a scheduled publication.
            if not getattr(m, 'from_scheduled', False):
                continue
            if not -5 <= (m.date - target).total_seconds() <= 3600:
                continue
        if bool(getattr(m, 'photo', None)) != photo_required:
            continue
        if not formatting_matches(m, desired):
            continue
        result.append(m)
    return result


def published_matches(telegram, channel, target, text, photo_required, formatting_matches, desired):
    """Query the actual target interval, not merely latest 200 channel posts."""
    # offset_date is exclusive; use one extra second at upper bound.
    messages = []
    for message in telegram.iter_messages(channel, offset_date=target + timedelta(seconds=3601), limit=1000):
        if message.date < target - timedelta(seconds=5):
            break
        messages.append(message)
    if len(messages) >= 1000:
        raise RuntimeError('Published history interval not exhausted')
    return exact_matches(messages, text, target, photo_required, formatting_matches, desired, scheduled=False)


def diagnostic(sheet, number, reason):
    """Status-cell note makes a failed row visible in the spreadsheet."""
    try:
        if hasattr(sheet, 'update_note'):
            sheet.update_note(f'F{number}', reason)
    except Exception as exc:
        print(f'REVIEW NOTE: row {number} - {type(exc).__name__}')