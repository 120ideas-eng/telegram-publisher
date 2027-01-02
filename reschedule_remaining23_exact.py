"""Plan and apply explicitly approved date-only reschedules; no content mutations.

No publishing, deletion, replacement, media uploads, entity regeneration, or
button editing. The caller must supply a specific approved list and explicit
apply flag. No CLI invocation or default write mode.
"""
from datetime import datetime, date
import hashlib
from publisher_safety import parse_schedule

APPROVED_PLAN = [{"route":"nalogi_de","row_id":26,"telegram_id":532,"old_date":"2027-01-18","old_time":"05:20","new_date":"2027-01-19","new_time":"05:20","J":"","photo_sha":"991294f85cc0868016bf51c40e2652081d5c37eb3c101cf00f18101b11015f7e","caption_sha":"6b66facb25f9ca19406b55c58c2c5bf30d078d54b03a6453e83d262047894ed2"},{"route":"nalogi_de","row_id":27,"telegram_id":553,"old_date":"2027-01-19","old_time":"05:20","new_date":"2027-01-21","new_time":"05:20","J":"","photo_sha":"01a0bd30d9be203481829015e157c729aba440f7285c8c00106dd6d2af97ce6d","caption_sha":"d651c0cb787e25507e3f6da522507e7deb3bb5f0d2342869054aa6f2ce6516f2"},{"route":"nalogi_de","row_id":28,"telegram_id":534,"old_date":"2027-01-20","old_time":"05:20","new_date":"2027-01-25","new_time":"05:20","J":"","photo_sha":"e63aaf69426e6e80cda1149bfc770a461ef8e01e276a4a8e0b485b6eeeeeffea","caption_sha":"2eb6c0d61b66c2d1ed9eaa4ac30a43b03bd7b637135ee030700ac81a32c5cf1f"},{"route":"nalogi_de","row_id":29,"telegram_id":535,"old_date":"2027-01-21","old_time":"05:20","new_date":"2027-01-27","new_time":"05:20","J":"","photo_sha":"58afd7906e1ae453293656de058a69db6c02b862b2d1ad31f5db148548589c30","caption_sha":"3257684c96891c98e44a9cc4b594079f6623b6e380a32cd6c92f1befebbf6194"},{"route":"nalogi_de","row_id":30,"telegram_id":545,"old_date":"2027-01-22","old_time":"05:20","new_date":"2027-01-29","new_time":"05:20","J":"","photo_sha":"6dfd541eeb72899c2045399fd544da1e809d514efd91025a9486e7f4656ec2fc","caption_sha":"27a2ada3242912e1a81271ce728436ea3f37496b1b023ddcda240e1405dd8d36"},{"route":"nalogi_de","row_id":31,"telegram_id":536,"old_date":"2027-01-23","old_time":"05:20","new_date":"2027-02-01","new_time":"05:10","J":"","photo_sha":"494486d07eff06dd30091c1e10907fc838dec7f283c293acc0ee2c333300d598","caption_sha":"a1ff2e71cdfa6eb98852e7f0286aed83072052f96415a8d4bae1627c9bf80445"},{"route":"nalogi_de","row_id":32,"telegram_id":537,"old_date":"2027-01-24","old_time":"05:20","new_date":"2027-02-03","new_time":"05:10","J":"","photo_sha":"0c450efbbcb76a3fe85fd16a057a0fda5f6106b1c3cc3c102e08191c4f00727a","caption_sha":"521063b412582e02bf7f769524464ae3314aca87b0384d5658d30a32f7b9f0d6"},{"route":"nalogi_de","row_id":35,"telegram_id":538,"old_date":"2027-01-25","old_time":"05:20","new_date":"2027-03-01","new_time":"05:10","J":"Обновить","photo_sha":"6ddb56ec04111637e072a1d427f82b9ea7fb326d72d99f191bcaca424e347fd3","caption_sha":"612a3e518ca4a93932426fbd725f0b75f5887c0476d89ae2199997f5f0f63680"},{"route":"nalogi_de","row_id":36,"telegram_id":539,"old_date":"2027-01-26","old_time":"05:20","new_date":"2027-04-05","new_time":"05:10","J":"Обновить","photo_sha":"0adb847e21383ad9f5599a58ed2ebaee9078ca5ce9046b22bcc3f7f615d6e652","caption_sha":"4a65a450337f28b5800d03bd781f923a8b16d554a1be3f233e5ce2be691df1de"},{"route":"nalogi_de","row_id":37,"telegram_id":540,"old_date":"2027-01-27","old_time":"05:20","new_date":"2027-02-17","new_time":"05:10","J":"Обновить","photo_sha":"3d80b710148454a4795226eeb8dd02b3cf5a2795505feae94b1939899d6e4c35","caption_sha":"2f2af478da09f443ce018561f6ad0cf5d22834b184ce2fc2b472b242528b4241"},{"route":"nalogi_de","row_id":38,"telegram_id":541,"old_date":"2027-01-28","old_time":"05:20","new_date":"2027-04-12","new_time":"05:10","J":"Обновить","photo_sha":"1c8eda870297c2ec9d2bac16ea49122e983b3cbf39317e92f31b420a3b00486a","caption_sha":"988c2576d91f726e05aaa26b76c4c355bf46620dc5b96e214d98320485d6b6db"},{"route":"nalogi_de","row_id":39,"telegram_id":542,"old_date":"2027-01-29","old_time":"05:20","new_date":"2027-03-22","new_time":"05:10","J":"Обновить","photo_sha":"83668cc20cdcc5fc8d46f48f17c31aa73d02b7c5e29e41d8b80e2561c0b04635","caption_sha":"2b276da2be08acb485b37b5db766a735689853fca13c5ec7642a9015949288b5"},{"route":"nalogi_de","row_id":40,"telegram_id":543,"old_date":"2027-01-30","old_time":"05:20","new_date":"2027-04-19","new_time":"05:10","J":"Обновить","photo_sha":"4211096b6954d70451d204486a60e8ac856ba310e300ea299cc72c1ea76e201b","caption_sha":"01222cec80db88e56df6fd4b0d94119319f5b24d0b87591fd97f393ec6d9d672"},{"route":"nalogi_de","row_id":41,"telegram_id":544,"old_date":"2027-01-31","old_time":"05:20","new_date":"2027-02-21","new_time":"05:10","J":"Обновить","photo_sha":"350f07e04f0a189d6e2da5f1d894dd4d14db0dd8e2e343a68674abf331e57e18","caption_sha":"f0969fea9d29ceeae110a30508caa138e10ba26cffe8fc2e3eb937d67c03ad64"},{"route":"nalogi_de","row_id":13,"telegram_id":517,"old_date":"2027-02-01","old_time":"05:10","new_date":"2027-02-28","new_time":"05:10","J":"","photo_sha":"87cf9d79c06ec243b44b69e5e38873ee5d126fef0d8a04a45ef96cdb43cc2bf7","caption_sha":"390fb6905053b27a507f71a09fd78e855ea489fb942f7493945db0278dc2504a"},{"route":"nalogi_de","row_id":12,"telegram_id":516,"old_date":"2027-02-03","old_time":"05:10","new_date":"2027-03-29","new_time":"05:10","J":"","photo_sha":"e47654e63dab938c1424dce2f85ebab314cfa1e23beeaf9a513d0ab23c4dedbd","caption_sha":"8597f7b1b33c2e813aaf3d7fef42bfee1f6d789736c06bb48951be8e901f2c59"},{"route":"saldo_de","row_id":27,"telegram_id":555,"old_date":"2027-01-17","old_time":"05:20","new_date":"2027-02-27","new_time":"05:10","J":"","photo_sha":"dafabd28ca2515b5b514e132aae813427c46a9f500123f4019a3613fea2a40de","caption_sha":"41b1abbb036d55df9d6fafddaf2f072db808519a27429e1addb8348d210989b0"},{"route":"saldo_de","row_id":34,"telegram_id":562,"old_date":"2027-01-24","old_time":"05:20","new_date":"2027-03-06","new_time":"05:10","J":"Обновить","photo_sha":"175f32e7789d3f1bedf713ce2ea9c6bb2c76e73d8e14d1c58dbe98a74abc390e","caption_sha":"23507642ca6abe8a3d7587fe5de069dd60e5a5c2c6b1e3d6de98d64a1ed34655"},{"route":"saldo_de","row_id":35,"telegram_id":563,"old_date":"2027-01-25","old_time":"05:20","new_date":"2027-03-23","new_time":"05:10","J":"Обновить","photo_sha":"9011818f1214c6879f66ab8b76709cfebcb2198e9619aef623a94c3dac021b83","caption_sha":"2b6805669a1ec7af20473b41121479d28f7761deb888cea924fc22e7837700dd"},{"route":"saldo_de","row_id":37,"telegram_id":565,"old_date":"2027-01-27","old_time":"05:20","new_date":"2027-03-30","new_time":"05:10","J":"Обновить","photo_sha":"cba25b0285202e0719b2f6b92d65526bbc5b295ee7f2c8834b0d9e3ba329cba4","caption_sha":"afb114c30bdb633ab2ba508103961e3db9423c0e8f5f93ae798dd77326a46ac6"},{"route":"saldo_de","row_id":39,"telegram_id":567,"old_date":"2027-01-29","old_time":"05:20","new_date":"2027-04-06","new_time":"05:10","J":"Обновить","photo_sha":"5956cc82eccf9c82e366df781b708a50a9196606f4cb8b8bb1f6869d6c02776f","caption_sha":"a5578442a96ba4a37f0e3275ee8df3ddbf8fca8cc230e7ed1c1daba828fe6fae"},{"route":"saldo_de","row_id":40,"telegram_id":568,"old_date":"2027-01-30","old_time":"05:20","new_date":"2027-03-18","new_time":"05:10","J":"Обновить","photo_sha":"962cd5a242fdd279efb7f2297541668a81b2353d49e4eb7c60146b913afd1aff","caption_sha":"d43dfe924b36f1b281e5e725cf291e33377d063599864cf7ffa6f98afb2a1a01"},{"route":"saldo_de","row_id":41,"telegram_id":569,"old_date":"2027-01-31","old_time":"05:20","new_date":"2027-03-13","new_time":"05:10","J":"Обновить","photo_sha":"0f3ab0199632fca1708af217689472f166bbf119c36da0ed77000ce0ceb4a10c","caption_sha":"bbaad0e46bf957917a951da107270b466b3a39e6d56cbdfd378c1b7a8ab7525d"}]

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
        if row[4].lower() != route or row[5] != "Запланировано" or row[6] != str(p["telegram_id"]) or row[9] != p["J"]:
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
        if original[4] != p["photo_sha"] or hashlib.sha256(m.message.encode()).hexdigest() != p["caption_sha"]:
            raise ValueError("actual content differs from audited source")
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
