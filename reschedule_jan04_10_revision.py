"""Plan and apply explicitly approved date-only reschedules; no content mutations.

No publishing, deletion, replacement, media uploads, entity regeneration, or
button editing. The caller must supply a specific approved list and explicit
apply flag. No CLI invocation or default write mode.
"""
from datetime import datetime, date
import hashlib
from publisher_safety import parse_schedule

APPROVED_PLAN = [{"route":"nalogi_de","row_id":14,"telegram_id":518,"old_date":"2027-02-05","old_time":"05:20","new_date":"2027-02-08","new_time":"05:10"},{"route":"nalogi_de","row_id":16,"telegram_id":520,"old_date":"2027-01-06","old_time":"05:20","new_date":"2027-02-05","new_time":"05:10"},{"route":"nalogi_de","row_id":18,"telegram_id":522,"old_date":"2027-01-08","old_time":"05:20","new_date":"2027-02-15","new_time":"05:10"},{"route":"nalogi_de","row_id":19,"telegram_id":523,"old_date":"2027-01-09","old_time":"05:20","new_date":"2027-02-22","new_time":"05:10"},{"route":"nalogi_de","row_id":23,"telegram_id":524,"old_date":"2027-01-10","old_time":"05:20","new_date":"2027-02-07","new_time":"05:10"},{"route":"saldo_de","row_id":15,"telegram_id":542,"old_date":"2027-01-04","old_time":"05:20","new_date":"2027-02-09","new_time":"05:10"},{"route":"saldo_de","row_id":16,"telegram_id":543,"old_date":"2027-01-06","old_time":"05:20","new_date":"2027-02-16","new_time":"05:10"},{"route":"saldo_de","row_id":3,"telegram_id":545,"old_date":"2027-01-07","old_time":"05:20","new_date":"2027-02-11","new_time":"05:10"},{"route":"saldo_de","row_id":19,"telegram_id":547,"old_date":"2027-01-09","old_time":"05:20","new_date":"2027-02-23","new_time":"05:10"},{"route":"saldo_de","row_id":20,"telegram_id":548,"old_date":"2027-01-10","old_time":"05:20","new_date":"2027-02-13","new_time":"05:10"},{"route":"saldo_de","row_id":13,"telegram_id":540,"old_date":"2027-02-02","old_time":"05:20","new_date":"2027-01-04","new_time":"05:20"},{"route":"saldo_de","row_id":17,"telegram_id":544,"old_date":"2027-02-06","old_time":"05:10","new_date":"2027-01-06","new_time":"05:20"}]

def _wire(obj):
    return bytes(obj) if obj is not None else b""

def _snapshot(telegram, message):
    photo = getattr(message, "photo", None)
    if getattr(message, "media", None) is not None and photo is None:
        raise ValueError("unsupported media type; no date edit")
    photo_hash = None
    if photo is not None:
        data = telegram.download_media(message, bytes)
        if not isinstance(data, bytes) or not data:
            raise ValueError("original photo cannot be verified")
        photo_hash = hashlib.sha256(data).hexdigest()
    return (
        message.id, message.message,
        tuple(sorted(_wire(e) for e in message.entities or [])),
        getattr(photo, "id", None), photo_hash,
        _wire(getattr(message, "reply_markup", None)),
        getattr(message, "via_bot_id", None),
        getattr(message, "post_author", None),
        getattr(message, "grouped_id", None),
        getattr(message, "silent", None),
        getattr(message, "noforwards", None),
        getattr(message, "effect", None),
    )

def _norm(row):
    return (list(row) + [""] * 14)[:14]

def _queue(telegram, channel):
    from telethon.tl.functions.messages import GetScheduledHistoryRequest
    reply = telegram(GetScheduledHistoryRequest(peer=channel, hash=0))
    if not hasattr(reply, "messages"):
        raise ValueError("scheduled queue unavailable")
    return list(reply.messages)

def _one(messages, mid):
    matches = [m for m in messages if m.id == mid]
    if len(matches) != 1:
        raise ValueError(f"scheduled ID {mid} absent or ambiguous")
    return matches[0]

def _safe(when, tz, now, seconds=7200):
    return (when - now(tz)).total_seconds() > seconds

def _order(records, queues):
    """Only moves whose target is free; no temporary dates or cycles."""
    left = list(records)
    occupied = {route: {m.date: m.id for m in q} for route, q in queues.items()}
    for route, q in queues.items():
        if len(occupied[route]) != len(q):
            raise ValueError("existing same-time scheduled posts require review")
    ordered = []
    while left:
        idx = next((i for i, r in enumerate(left)
                    if occupied[r["route"]].get(r["target"]) in (None, r["mid"])), None)
        if idx is None:
            raise ValueError("target conflicts/cycle; no edits attempted")
        r = left.pop(idx)
        if occupied[r["route"]].get(r["old"]) != r["mid"]:
            raise ValueError("source date collision")
        occupied[r["route"]].pop(r["old"])
        occupied[r["route"]][r["target"]] = r["mid"]
        ordered.append(r)
    return ordered

def reschedule_only(telegram, sheets, plan, tz, *, apply=False, now=datetime.now):
    """plan list: route, row_id, telegram_id, old_date, new_date (ISO yyyy-mm-dd).
    The actual sheet date and Telegram date/time must both match old_date.
    Only B of the exact selected row is written, only after queue verification.
    Input plan must be user-approved before caller sets apply=True.
    """
    from telethon.tl.functions.messages import EditMessageRequest
    from telethon.errors import MessageNotModifiedError, FloodWaitError
    from time import sleep

    allowed = {"saldo_de", "nalogi_de"}
    if not plan:
        return []
    if len({(p["route"], str(p["row_id"])) for p in plan}) != len(plan):
        raise ValueError("duplicate requested row")
    if len({(p["route"], int(p["telegram_id"])) for p in plan}) != len(plan):
        raise ValueError("duplicate requested Telegram ID")
    if any(p["route"] not in allowed for p in plan):
        raise ValueError("route outside approved channels")
    channels = {route: telegram.get_entity(route) for route in {p["route"] for p in plan}}
    for route, channel in channels.items():
        if str(getattr(channel, "username", "") or "").lower() != route:
            raise ValueError("resolved channel mismatch")
    queues = {route: _queue(telegram, c) for route, c in channels.items()}
    records = []
    for p in plan:
        route = p["route"]; sheet = sheets[route]
        raw_rows = sheet.get_all_values()
        hits = [(i, _norm(r)) for i, r in enumerate(raw_rows[1:], 2)
                if r and str(r[0]) == str(p["row_id"])]
        if len(hits) != 1:
            raise ValueError("row absent or ambiguous")
        n, row = hits[0]
        if row[4].lower() != route or row[5] != "Запланировано" or row[6] != str(p["telegram_id"]) or row[9]:
            raise ValueError("row route/status/ID/J differs")
        old = parse_schedule(row[1], row[2], tz)
        if old.date() != date.fromisoformat(p["old_date"]):
            raise ValueError("sheet date not approved source")
        new_day = date.fromisoformat(p["new_date"])
        target = datetime.combine(new_day, old.timetz()).replace(tzinfo=tz)
        if p not in APPROVED_PLAN or old.strftime("%H:%M") != p["old_time"]:
            raise ValueError("unapproved date/time")
        h,m=map(int,p["new_time"].split(":"))
        target=target.replace(hour=h,minute=m,second=0,microsecond=0)
        if old.date() == new_day:
            raise ValueError("date unchanged")
        if old.time() != target.time() and not p.get("new_time"):
            raise ValueError("time changed unexpectedly")
        if not _safe(old, tz, now) or not _safe(target, tz, now):
            raise ValueError("source/target date too close or passed")
        mid = int(row[6]); m = _one(queues[route], mid)
        if m.date != old:
            raise ValueError("actual scheduled date differs from approved source")
        if getattr(m, "grouped_id", None):
            raise ValueError("album not supported")
        original = _snapshot(telegram, m)
        records.append(dict(route=route, sheet=sheet, row=row, n=n, old=old,
                            target=target, mid=mid, original=original))
    if len({(r["route"], r["target"]) for r in records}) != len(records):
        raise ValueError("duplicate target date/time")
    ordered = _order(records, queues)
    if not apply:
        return [(r["route"],r["row"][0],r["mid"],r["old"].isoformat(),r["target"].isoformat())
                for r in ordered]
    done = []
    flood_seen = False
    for r in ordered:
        route, sheet, n, row, mid = (r[k] for k in ("route","sheet","n","row","mid"))
        old, target, original = (r[k] for k in ("old","target","original"))
        if _norm(sheet.row_values(n)) != row:
            raise ValueError("sheet changed before date edit")
        queue = _queue(telegram, channels[route]); m = _one(queue, mid)
        if m.date != old or _snapshot(telegram,m) != original:
            raise ValueError("scheduled record changed before date edit")
        if any(x.id != mid and x.date == target for x in queue):
            raise ValueError("target date occupied")
        if not _safe(old, tz, now) or not _safe(target, tz, now):
            raise ValueError("source/target date no longer safe")
        # No message, media, entities, or markup passed: native date edit only.
        sleep(6)
        try:
            telegram(EditMessageRequest(peer=channels[route], id=mid, schedule_date=target))
        except FloodWaitError as exc:
            print("FLOOD WAIT",exc.seconds,"seconds",route,mid,flush=True)
            if flood_seen or exc.seconds > 120:
                raise
            flood_seen=True
            sleep(exc.seconds+2)
            fresh=_queue(telegram,channels[route])
            current=_one(fresh,mid)
            if current.date!=old or _snapshot(telegram,current)!=original or _norm(sheet.row_values(n))!=row or any(x.id!=mid and x.date==target for x in fresh):
                raise RuntimeError("REVIEW after flood wait: state changed")
            if not _safe(old,tz,now) or not _safe(target,tz,now):
                raise RuntimeError("date no longer safe")
            telegram(EditMessageRequest(peer=channels[route], id=mid, schedule_date=target))
        except MessageNotModifiedError:
            pass
        q2 = _queue(telegram, channels[route]); moved = _one(q2, mid)
        if moved.date != target or _snapshot(telegram,moved) != original:
            raise RuntimeError(f"REVIEW {route}/{mid}: actual content or date differs; sheet untouched")
        if len(q2) != len(queue) or {m.id for m in q2} != {m.id for m in queue}:
            raise RuntimeError(f"REVIEW {route}/{mid}: queue membership changed; sheet untouched")
        if _norm(sheet.row_values(n)) != row:
            raise RuntimeError(f"REVIEW {route}/{mid}: sheet changed; no sheet write")
        # Preserve numeric date cells and string-date cells; do not touch format.
        raw = sheet.get(f"B{n}", value_render_option="UNFORMATTED_VALUE")
        value = raw[0][0] if raw and raw[0] else None
        if isinstance(value, (int,float)) and not isinstance(value,bool):
            newval = (target.date() - date(1899,12,30)).days
        else:
            newval = target.strftime("%d.%m.%Y")
        if old.time() != target.time():
            raw_time = sheet.get(f"C{n}", value_render_option="UNFORMATTED_VALUE")
            v = raw_time[0][0] if raw_time and raw_time[0] else None
            newtime = (target.hour*3600+target.minute*60+target.second)/86400 if isinstance(v,(int,float)) and not isinstance(v,bool) else target.strftime("%H:%M:%S")
            sheet.update(range_name=f"B{n}:C{n}", values=[[newval,newtime]], value_input_option="RAW")
        else:
            sheet.update(range_name=f"B{n}", values=[[newval]], value_input_option="RAW")
        latest = _norm(sheet.row_values(n))
        if (latest[:1] != row[:1] or latest[3:] != row[3:] or (old.time() == target.time() and latest[2] != row[2])
                or parse_schedule(latest[1], latest[2], tz) != target):
            raise RuntimeError(f"REVIEW {route}/{mid}: date-cell read-back mismatch; do not retry")
        done.append((route,row[0],mid,target.isoformat()))
        print("DATE ONLY VERIFIED",route,row[0],mid,old.isoformat(),target.isoformat())
    return done
