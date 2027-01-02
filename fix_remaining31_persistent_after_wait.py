import os,json,hashlib,copy,asyncio,io,time,re,uuid
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
import gspread
from google.oauth2.service_account import Credentials
from telethon import TelegramClient,functions,types,events
from telethon.sessions import StringSession
from telethon.errors import RPCError,FloodWaitError
from inline_buttons import styled_markup,markup_matches,bot_settings
from publisher_safety import parse_schedule
from rich_text import read_cell,entity_specs,canonical
from photo_drive import find_photo_by_url
PLAN=[{"route":"nalogi_de","id":25,"tg":551,"J":"","site":"https://myberlin.online/berlin-life/telefon-doweria","target":"2027-01-13","target_time":"05:20","photo_sha":"b272c60e51f676ba694787a2f0efd6f0eec099130e2fb88bd947b0cc3f861f6a","caption_sha":"7f16eef8bcd096ec8c5e59a615bbafcd18c6505f90be4f2e2fea1ac71c2beaa2","emoji":""},{"route":"saldo_de","id":24,"tg":577,"J":"","site":"https://myberlin.online/integration/niederlassungserlaubnis-germany","target":"2027-01-14","target_time":"05:20","photo_sha":"3de4fbd4142f0de0fda16833c14657905bf7f6ec1b46c6df6f0bf7bab720e289","caption_sha":"258094fec4ef247ff60cba8d8d3e12c5e96be79f5b5edb57c2a2c24d61187dd3","emoji":""},{"route":"nalogi_de","id":11,"tg":552,"J":"","site":"https://myberlin.online/be-connected/streaming-dienste-germaniya","target":"2027-01-15","target_time":"05:20","photo_sha":"f0fea0767c57b0da1eb7d282b0804e279e4bee2bb93d41a333e902b2a2ce67d1","caption_sha":"cd982b21c8fa0a32b2160c1d823f5e9e60ef03df3e05c8f4a8e9c503e064253a","emoji":"💶"},{"route":"nalogi_de","id":26,"tg":532,"J":"","site":"https://myberlin.online/pets/pravila-dlya-vladeltsev-sobak-germany","target":"2027-01-19","target_time":"05:20","photo_sha":"991294f85cc0868016bf51c40e2652081d5c37eb3c101cf00f18101b11015f7e","caption_sha":"6b66facb25f9ca19406b55c58c2c5bf30d078d54b03a6453e83d262047894ed2"},{"route":"nalogi_de","id":27,"tg":553,"J":"","site":"https://myberlin.online/berlin-life/gardens","target":"2027-01-21","target_time":"05:20","photo_sha":"01a0bd30d9be203481829015e157c729aba440f7285c8c00106dd6d2af97ce6d","caption_sha":"d651c0cb787e25507e3f6da522507e7deb3bb5f0d2342869054aa6f2ce6516f2"},{"route":"nalogi_de","id":28,"tg":534,"J":"","site":"https://myberlin.online/pets/pravila-dlya-vladeltsev-koshek-germany","target":"2027-01-25","target_time":"05:20","photo_sha":"e63aaf69426e6e80cda1149bfc770a461ef8e01e276a4a8e0b485b6eeeeeffea","caption_sha":"2eb6c0d61b66c2d1ed9eaa4ac30a43b03bd7b637135ee030700ac81a32c5cf1f"},{"route":"nalogi_de","id":29,"tg":535,"J":"","site":"https://myberlin.online/geld/dopolnitelnoe-strakhovanie-v-germanii","target":"2027-01-27","target_time":"05:20","photo_sha":"58afd7906e1ae453293656de058a69db6c02b862b2d1ad31f5db148548589c30","caption_sha":"3257684c96891c98e44a9cc4b594079f6623b6e380a32cd6c92f1befebbf6194"},{"route":"nalogi_de","id":30,"tg":545,"J":"","site":"https://myberlin.online/selbstndigkeit/germany-gewerbe-oder-freier-beruf","target":"2027-01-29","target_time":"05:20","photo_sha":"6dfd541eeb72899c2045399fd544da1e809d514efd91025a9486e7f4656ec2fc","caption_sha":"27a2ada3242912e1a81271ce728436ea3f37496b1b023ddcda240e1405dd8d36"},{"route":"nalogi_de","id":31,"tg":536,"J":"","site":"https://myberlin.online/pets/kleintieren-v-wohniedlung","target":"2027-02-01","target_time":"05:10","photo_sha":"494486d07eff06dd30091c1e10907fc838dec7f283c293acc0ee2c333300d598","caption_sha":"a1ff2e71cdfa6eb98852e7f0286aed83072052f96415a8d4bae1627c9bf80445"},{"route":"nalogi_de","id":32,"tg":537,"J":"","site":"https://myberlin.online/geld/abofalle-berlin-internet-podpiski","target":"2027-02-03","target_time":"05:10","photo_sha":"0c450efbbcb76a3fe85fd16a057a0fda5f6106b1c3cc3c102e08191c4f00727a","caption_sha":"521063b412582e02bf7f769524464ae3314aca87b0384d5658d30a32f7b9f0d6"},{"route":"nalogi_de","id":35,"tg":538,"J":"Обновить","site":"https://myberlin.online/geld/sozialrecht","target":"2027-03-01","target_time":"05:10","photo_sha":"6ddb56ec04111637e072a1d427f82b9ea7fb326d72d99f191bcaca424e347fd3","caption_sha":"612a3e518ca4a93932426fbd725f0b75f5887c0476d89ae2199997f5f0f63680"},{"route":"nalogi_de","id":36,"tg":539,"J":"Обновить","site":"https://myberlin.online/geld/podatkovi-klasy-v-nimechchini","target":"2027-04-05","target_time":"05:10","photo_sha":"0adb847e21383ad9f5599a58ed2ebaee9078ca5ce9046b22bcc3f7f615d6e652","caption_sha":"4a65a450337f28b5800d03bd781f923a8b16d554a1be3f233e5ce2be691df1de"},{"route":"nalogi_de","id":37,"tg":540,"J":"Обновить","site":"https://myberlin.online/geld/skolko-vremeni-hranyatsya-dannye-v-schufa","target":"2027-02-17","target_time":"05:10","photo_sha":"3d80b710148454a4795226eeb8dd02b3cf5a2795505feae94b1939899d6e4c35","caption_sha":"2f2af478da09f443ce018561f6ad0cf5d22834b184ce2fc2b472b242528b4241"},{"route":"nalogi_de","id":38,"tg":541,"J":"Обновить","site":"https://myberlin.online/geld/lohnfaendungen","target":"2027-04-12","target_time":"05:10","photo_sha":"1c8eda870297c2ec9d2bac16ea49122e983b3cbf39317e92f31b420a3b00486a","caption_sha":"988c2576d91f726e05aaa26b76c4c355bf46620dc5b96e214d98320485d6b6db"},{"route":"nalogi_de","id":39,"tg":542,"J":"Обновить","site":"https://myberlin.online/geld/mahnung-eli-ne-splachuyete-rahunok","target":"2027-03-22","target_time":"05:10","photo_sha":"83668cc20cdcc5fc8d46f48f17c31aa73d02b7c5e29e41d8b80e2561c0b04635","caption_sha":"2b276da2be08acb485b37b5db766a735689853fca13c5ec7642a9015949288b5"},{"route":"nalogi_de","id":40,"tg":543,"J":"Обновить","site":"https://myberlin.online/geld/berlin-senior-sicherheit","target":"2027-04-19","target_time":"05:10","photo_sha":"4211096b6954d70451d204486a60e8ac856ba310e300ea299cc72c1ea76e201b","caption_sha":"01222cec80db88e56df6fd4b0d94119319f5b24d0b87591fd97f393ec6d9d672"},{"route":"nalogi_de","id":41,"tg":544,"J":"Обновить","site":"https://myberlin.online/geld/post-empfang-absenz","target":"2027-02-21","target_time":"05:10","photo_sha":"350f07e04f0a189d6e2da5f1d894dd4d14db0dd8e2e343a68674abf331e57e18","caption_sha":"f0969fea9d29ceeae110a30508caa138e10ba26cffe8fc2e3eb937d67c03ad64"},{"route":"nalogi_de","id":13,"tg":517,"J":"","site":"https://myberlin.online/geld/aufbewahrungsfristen-dokumente","target":"2027-02-28","target_time":"05:10","photo_sha":"87cf9d79c06ec243b44b69e5e38873ee5d126fef0d8a04a45ef96cdb43cc2bf7","caption_sha":"390fb6905053b27a507f71a09fd78e855ea489fb942f7493945db0278dc2504a"},{"route":"nalogi_de","id":12,"tg":516,"J":"","site":"https://myberlin.online/berlin-life/kuehle-raeume","target":"2027-03-29","target_time":"05:10","photo_sha":"e47654e63dab938c1424dce2f85ebab314cfa1e23beeaf9a513d0ab23c4dedbd","caption_sha":"8597f7b1b33c2e813aaf3d7fef42bfee1f6d789736c06bb48951be8e901f2c59"},{"route":"saldo_de","id":27,"tg":555,"J":"","site":"https://myberlin.online/berlin-life/berlin-regierender-buergermeister","target":"2027-02-27","target_time":"05:10","photo_sha":"dafabd28ca2515b5b514e132aae813427c46a9f500123f4019a3613fea2a40de","caption_sha":"41b1abbb036d55df9d6fafddaf2f072db808519a27429e1addb8348d210989b0"},{"route":"saldo_de","id":28,"tg":556,"J":"","site":"https://myberlin.online/job/aufhebungsvertrag","target":"2027-01-18","target_time":"05:20","photo_sha":"e66760b7dc29edc3a1c7901213122e6da29e7113473c294077105a8cf4d5d4b7","caption_sha":"abdb314ca1ae619e9878af95219edc753b5a166ea2df4bc8ac5e6396a1f8e3f7"},{"route":"saldo_de","id":30,"tg":578,"J":"","site":"https://myberlin.online/job/betriebsferien","target":"2027-01-20","target_time":"05:20","photo_sha":"c21e10d8c3d67f9a88b2750c7679f3a00251e76ee7524702cddb9106cd1d2453","caption_sha":"be772e78db123403a91f7da245465005af2b56a356a706ea2d909ac2e88c5490"},{"route":"saldo_de","id":32,"tg":560,"J":"","site":"https://myberlin.online/job/employee-control","target":"2027-01-22","target_time":"05:20","photo_sha":"949dbef93867780dcbfe37ca220dfbe0d368e04f86d4c4a13e9a7ed279d8cfe8","caption_sha":"03d48753b163614db88388cb43ea6f5eda64fe3eede967546182762641b2cbe4"},{"route":"saldo_de","id":34,"tg":562,"J":"Обновить","site":"https://myberlin.online/job/trudovyi-dohovir-u-nimechchyni-shcho-potribno-znaty","target":"2027-03-06","target_time":"05:10","photo_sha":"175f32e7789d3f1bedf713ce2ea9c6bb2c76e73d8e14d1c58dbe98a74abc390e","caption_sha":"23507642ca6abe8a3d7587fe5de069dd60e5a5c2c6b1e3d6de98d64a1ed34655"},{"route":"saldo_de","id":35,"tg":563,"J":"Обновить","site":"https://myberlin.online/job/timchasova-robota-v-nimechchyni-perevagy-ta-nedoliky","target":"2027-03-23","target_time":"05:10","photo_sha":"9011818f1214c6879f66ab8b76709cfebcb2198e9619aef623a94c3dac021b83","caption_sha":"2b6805669a1ec7af20473b41121479d28f7761deb888cea924fc22e7837700dd"},{"route":"saldo_de","id":36,"tg":564,"J":"Обновить","site":"https://myberlin.online/job/minijob-v-nimechchini","target":"2027-01-26","target_time":"05:20","photo_sha":"8dbaf75645ba851317d9d21e0c60afb88a3635dfff68e67b605030d22b39f250","caption_sha":"0be7d2376f08ad89a861ec1e005abd7c94cb8f999bc3a30537b37c7b8ed3beb0"},{"route":"saldo_de","id":37,"tg":565,"J":"Обновить","site":"https://myberlin.online/job/kinderkrankengeld-v-germanii-kto-mozhet-poluchit-posobie","target":"2027-03-30","target_time":"05:10","photo_sha":"cba25b0285202e0719b2f6b92d65526bbc5b295ee7f2c8834b0d9e3ba329cba4","caption_sha":"afb114c30bdb633ab2ba508103961e3db9423c0e8f5f93ae798dd77326a46ac6"},{"route":"saldo_de","id":38,"tg":566,"J":"Обновить","site":"https://myberlin.online/job/poisk-rabotyi-v-kak-nachat-karieru","target":"2027-01-28","target_time":"05:20","photo_sha":"a40812e22303b841951a1ae9fd5f78dfd2d626068497cd2d95b4808d627a46ed","caption_sha":"4d11561aa9d0952f5ddfecc4615495cd6d8283f60206f7e3be0ac8e153cd70e2"},{"route":"saldo_de","id":39,"tg":567,"J":"Обновить","site":"https://myberlin.online/job/smalltalk-phase-sobesedovanie-v-germanii","target":"2027-04-06","target_time":"05:10","photo_sha":"5956cc82eccf9c82e366df781b708a50a9196606f4cb8b8bb1f6869d6c02776f","caption_sha":"a5578442a96ba4a37f0e3275ee8df3ddbf8fca8cc230e7ed1c1daba828fe6fae"},{"route":"saldo_de","id":40,"tg":568,"J":"Обновить","site":"https://myberlin.online/job/kennenlernphase-sobesedovanie-v-germanii-voprosy-i-otvety","target":"2027-03-18","target_time":"05:10","photo_sha":"962cd5a242fdd279efb7f2297541668a81b2353d49e4eb7c60146b913afd1aff","caption_sha":"d43dfe924b36f1b281e5e725cf291e33377d063599864cf7ffa6f98afb2a1a01"},{"route":"saldo_de","id":41,"tg":569,"J":"Обновить","site":"https://myberlin.online/bildung/jobcenter-weiterbildung-perepodgotovka","target":"2027-03-13","target_time":"05:10","photo_sha":"0f3ab0199632fca1708af217689472f166bbf119c36da0ed77000ce0ceb4a10c","caption_sha":"bbaad0e46bf957917a951da107270b466b3a39e6d56cbdfd378c1b7a8ab7525d"}]
PUBLIC_POOL={"nalogi_de":[429,428,427,426,425,424,423,422,421,420,419,418,417,415,414,413,412,411,406,399,398,397,396,395,394,393,392,391,390,389,388,387,386,385,384,383,382,381,380,379,378,377,376,375,374,373,372,371,370,369,368,367,366,365,364,363,362,361,360,359,358,357,356,355,354],"saldo_de":[432,431,430,429,428,427,426,425,424,423,422,421,420,419,418,417,416,415,406,404,403,401,399,398,397,396,395,394,393,392,391,390,389,388,387,386,385,384,383,382,380,379,378,377,376,375,373,372,371,370,369,368,367,366,365,364,363,361,360,359,357,355,354,353,352],"myberlin_online":[3334,3333,3332,3331,3330,3329,3328,3327,3326,3325,3324,3323,3322,3321,3320,3319,3318,3317,3316,3315,3314,3313,3312,3311,3310,3309,3308,3307,3306,3305,3304,3303,3302,3301,3299,3298,3297,3296,3295,3294,3293,3292,3291,3290,3289,3288,3287,3286,3285,3284,3283,3282,3281,3280,3279,3278,3277,3276,3275,3273,3272,3271,3270,3269,3268,3267,3266,3265,3264,3263]}
TZ=ZoneInfo('Europe/Berlin')
LABELS=['@Налоги_de','@Бухгалтерия_de','@Теперь я живу в Берлине','www.myBERLIN.online']
def sig(es):return sorted(bytes(e) for e in es or [])
def sha(b):return hashlib.sha256(b).hexdigest()
def u16(s):return len(s.encode('utf-16-le'))//2
def rowat(s,n):return (s.row_values(n)+['']*14)[:14]
def safe(d):return (d-datetime.now(TZ)).total_seconds()>7200
def ack_delete(res,mid):
    a=[x for x in getattr(res,'updates',[]) if isinstance(x,types.UpdateDeleteScheduledMessages) and mid in x.messages]
    return len(a)==1 and not getattr(a[0],'sent_messages',None)
def normalize(es):
    kinds={'MessageEntityBold':'bold','MessageEntityItalic':'italic','MessageEntityUnderline':'underline','MessageEntityStrike':'strike','MessageEntityTextUrl':'link'}
    return canonical([(kinds[type(e).__name__],e.offset,e.length,getattr(e,'url','')) for e in es or [] if type(e).__name__ in kinds])
def desired(row,cell,m,rec):
    txt=row[3];newtxt=txt
    assert cell['formattedValue']==txt
    if rec['route']=='saldo_de' and rec['id']==28:
        assert 'В Германии сроки хранения зависят от вида документа:' in txt
    else:
        assert m.message==txt
    if not rec['J'] and not (rec['route']=='saldo_de' and rec['id']==28):
        assert canonical(entity_specs(cell,txt))==normalize(m.entities),'sheet entity mismatch'
    runs=copy.deepcopy(cell['textFormatRuns'])
    # Minimal explicitly agreed framing and signature text only. Map every UTF-16 run boundary.
    edits=[]
    def rep(old,new):
        assert txt.count(old)==1,(rec['id'],old)
        p=txt.index(old);edits.append((p,p+len(old),new))
    if rec['route']=='nalogi_de':
        if rec['id']==26:rep('На этой неделе говорим о братьях наших меньших. Сегодня часть 1 из 7.','Начинаем серию о братьях наших меньших. Часть 1 из 7.')
        elif rec['id']==27:
            p=txt.index('\n\n\n')+3;edits.append((p,p,'Серия о животных. Часть 2 из 7.\n\n\n'))
        elif 28<=rec['id']<=32:rep(f'Неделя животных. Часть {rec["id"]-25} из 7.',f'Серия о животных. Часть {rec["id"]-25} из 7.')
    if rec['route']=='saldo_de' and rec['id'] in (27,34,41):
        rep('Воскресный кейс','Субботний кейс')
    p=txt.rindex('@Теперь я живу в Берлине')+len('@Теперь я живу в Берлине')
    if txt[p:p+len('\nБерлин на ладони')]=='\nБерлин на ладони':
        edits.append((p,p,'\n'))
    # Replace non-thematic repeated plane emoji only, same UTF-16 length.
    if '✈️ @Налоги_de' in txt:
        if rec.get('emoji') or (rec['route']=='nalogi_de' and rec['id'] in (12,13)):
            emoji=rec.get('emoji') or ('🔧' if rec['id']==12 else '🤒')
            tail='\n'.join('✈️ '+l for l in LABELS[:3])
            assert txt.count(tail)==1
            rep(tail,tail.replace('✈️',emoji))
    # Replace footer URI runs in old offsets before shifting.
    for label,url in zip(LABELS,rec['links']):
        start=u16(txt[:txt.rindex(label)]); end=start+u16(label)
        ri=[i for i,r in enumerate(runs) if r.get('startIndex',0)<=start and (runs[i+1].get('startIndex',0) if i+1<len(runs) else u16(txt))>=end and r.get('format',{}).get('link',{}).get('uri')]
        assert len(ri)==1
        runs[ri[0]]['format']['link']['uri']=url
    # Plane-tail spans have internal link runs, so apply those equal-length replacements without moving offsets.
    offset_edits=[]
    for a,b,v in sorted(edits):
        if u16(txt[a:b])==u16(v):continue
        offset_edits.append((u16(txt[:a]),u16(txt[:b]),u16(v)))
    for i,r in enumerate(runs):
        oldpos=r.get('startIndex',0);pos=oldpos
        for a,b,lenv in offset_edits:
            if a<oldpos<b:raise ValueError('format run inside changing text span')
            if oldpos>=b and not (a==b==oldpos):pos+=lenv-(b-a)
        if pos or 'startIndex' in r:r['startIndex']=pos
    for a,b,v in sorted(edits,reverse=True):newtxt=newtxt[:a]+v+newtxt[b:]
    check=copy.deepcopy(cell);check['formattedValue']=newtxt;check['textFormatRuns']=runs
    ents=[]
    classes={'bold':types.MessageEntityBold,'italic':types.MessageEntityItalic,'underline':types.MessageEntityUnderline,'strike':types.MessageEntityStrike}
    for kind,offset,length,url in entity_specs(check,newtxt):
        ents.append(types.MessageEntityTextUrl(offset,length,url) if kind=='link' else classes[kind](offset,length))
    # Preserve unsupported actual entities only when they remain exact, never silently drop one.
    known={'MessageEntityBold','MessageEntityItalic','MessageEntityUnderline','MessageEntityStrike','MessageEntityTextUrl'}
    extra=[e for e in m.entities or [] if type(e).__name__ not in known]
    for e in extra:
        assert m.message==txt,'unsupported entity in outdated caption'
        copy_e=copy.deepcopy(e);a0=e.offset;b0=e.offset+e.length
        assert not any(a0<b and b0>a for a,b,_ in offset_edits),'unsupported entity intersects text edit'
        copy_e.offset=a0+sum(lenv-(b-a) for a,b,lenv in offset_edits if b<=a0)
        ents.append(copy_e)
    assert u16(newtxt)<=1024
    return newtxt,runs,ents
async def main():
    assert datetime.now(timezone.utc)>=datetime(2027,1,2,12,55,tzinfo=timezone.utc),'Telegram FloodWait cooldown; no connection before expiry'
    cli=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    await cli.connect();cli.flood_sleep_threshold=0
    assert await cli.is_user_authorized()
    bot=await cli.get_entity('myBERLIN_media_bot');assert bot.bot and bot.username.lower()=='myberlin_media_bot'
    book=gspread.authorize(Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])).open_by_key('1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo')
    sheets={'nalogi_de':book.get_worksheet_by_id(840003),'saldo_de':book.get_worksheet_by_id(840004)}
    channels={n:await cli.get_entity(n) for n in ('nalogi_de','saldo_de','myberlin_online')}
    assert all(c.username.lower()==n for n,c in channels.items())
    # Select only separately verified published message IDs, not inferred from history.
    verified={}
    for n,c in channels.items():
        ids=PUBLIC_POOL[n]
        msgs=await cli.get_messages(c,ids=ids)
        available={m.id for m in msgs if isinstance(m,types.Message) and m.post}
        verified[n]=[i for i in ids if i in available]
        assert len(verified[n])>=len(PLAN),f'not enough verified links {n}'
    for i,rec in enumerate(PLAN):
        rec['links']=[f'https://t.me/{n}/{verified[n][i]}' for n in ('nalogi_de','saldo_de','myberlin_online')]+[rec['site']]
    print('PUBLIC FOOTER LINKS VERIFIED',len(PLAN),flush=True)
    async def queue(chan):
        q=await cli(functions.messages.GetScheduledHistoryRequest(peer=chan,hash=0))
        return list(q.messages)
    facts=[]
    for rec in PLAN:
        sh=sheets[rec['route']]; chan=channels[rec['route']]
        hits=[i for i,v in enumerate(sh.col_values(1),1) if v==str(rec['id'])]
        assert len(hits)==1
        n=hits[0];row=rowat(sh,n);mid=rec['tg'];d=parse_schedule(row[1],row[2],TZ)
        assert row[6]==str(mid) and row[5]=='Запланировано' and row[4]==rec['route'] and row[9]==rec['J'] and safe(d)
        if rec['target']: assert d.strftime('%Y-%m-%d %H:%M')==rec['target']+' '+rec['target_time']
        q=await queue(chan);a=[m for m in q if m.id==mid]
        assert len(a)==1
        old=a[0];pairs=(tuple(row[10:12]),tuple(row[12:14]))
        assert old.date==d and old.photo and old.via_bot_id==bot.id and markup_matches(old,pairs) and (old.message==row[3] or (rec['route']=='saldo_de' and rec['id']==28))
        assert len([m for m in q if m.date==d])==1
        cell=read_cell(sh,n); text,runs,entities=desired(row,cell,old,rec)
        image=await cli.download_media(old,bytes);assert image and sha(image)==rec['photo_sha'] and sha(old.message.encode())==rec['caption_sha']
        facts.append((rec,sh,chan,n,row,cell,d,old,pairs,text,runs,entities,image))
    print('PREFLIGHT VERIFIED',len(facts),flush=True)
    # One bot authorization for the entire verified batch, only after cooldown.
    token,name=bot_settings()
    botclient=TelegramClient(StringSession(),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    botclient.flood_sleep_threshold=0
    await botclient.start(bot_token=token)
    botme=await botclient.get_me()
    assert botme.bot and botme.username.lower()==name
    me=await cli.get_me()
    bot_entity=await cli.get_input_entity(name)
    pending=None
    @botclient.on(events.InlineQuery)
    async def answer(event):
        p=pending
        if p is None or event.sender_id!=me.id or event.text!=p['nonce']:return
        p['photo'].seek(0)
        result=await event.builder.photo(p['photo'],id=p['nonce'],text=p['text'],parse_mode=None,buttons=styled_markup(p['pairs']))
        result.send_message.entities=list(p['entities'])
        await event.answer([result],cache_time=0,private=True)
    async def send_fixed(chan,text,photo,d,entities,pairs,validate):
        nonlocal pending
        nonce='publisher-'+uuid.uuid4().hex
        pending={'nonce':nonce,'photo':photo,'text':text,'entities':entities,'pairs':pairs}
        try:
            results=await asyncio.wait_for(cli(functions.messages.GetInlineBotResultsRequest(bot=bot_entity,peer=chan,query=nonce,offset='')),timeout=60)
        finally:
            pending=None
        assert len(results.results)==1
        selected=results.results[0];payload=selected.send_message
        assert selected.id==nonce and selected.photo and payload.message==text and sig(payload.entities)==sig(entities) and markup_matches(payload,pairs,check_style=True)
        assert validate()
        result=await cli(functions.messages.SendInlineBotResultRequest(peer=chan,query_id=results.query_id,id=selected.id,random_id=int.from_bytes(os.urandom(8),'little',signed=True),schedule_date=d))
        matches=[u.message for u in getattr(result,'updates',[]) if isinstance(u,types.UpdateNewScheduledMessage)]
        assert len(matches)==1
        return matches[0]
    native_ok=False
    for rec,sh,chan,n,row,cell,d,old,pairs,text,runs,entities,image in facts:
        mid=old.id;newid=None;sent_attempt=False;delete_attempt=False
        def unchanged_row():
            return rowat(sh,n)==row and read_cell(sh,n).get('textFormatRuns')==cell.get('textFormatRuns') and safe(d)
        def oldmatch(m):
            return m.id==mid and m.date==d and m.message==old.message and m.photo and m.photo.id==old.photo.id and sig(m.entities)==sig(old.entities) and bytes(m.reply_markup)==bytes(old.reply_markup) and m.via_bot_id==bot.id
        async def verify(m):
            return m.date==d and m.message==text and m.photo and m.via_bot_id==bot.id and sig(m.entities)==sig(entities) and markup_matches(m,pairs,check_style=True) and sha(await cli.download_media(m,bytes))==sha(image)
        async def rollback():
            q=await queue(chan); original=[m for m in q if oldmatch(m)]
            candidates=[m for m in q if m.id!=mid and m.date==d and m.message==text and m.via_bot_id==bot.id and markup_matches(m,pairs,check_style=True)]
            if newid is not None:candidates=[m for m in candidates if m.id==newid]
            if len(original)!=1 or not safe(d):return False
            if len(candidates)==0:return len([m for m in q if m.date==d])==1
            if len(candidates)!=1:return False
            rm=candidates[0].id
            res=await cli(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[rm]))
            q=await queue(chan)
            return ack_delete(res,rm) and len([m for m in q if m.date==d])==1 and any(oldmatch(m) for m in q) and not any(m.id==rm for m in q)
        def table_write(newid):
            assert unchanged_row()
            data=[{'updateCells':{'range':{'sheetId':sh.id,'startRowIndex':n-1,'endRowIndex':n,'startColumnIndex':3,'endColumnIndex':4},'rows':[{'values':[{'userEnteredValue':{'stringValue':text},'textFormatRuns':runs}]}],'fields':'userEnteredValue,textFormatRuns'}}]
            if newid!=mid:
                data.append({'updateCells':{'range':{'sheetId':sh.id,'startRowIndex':n-1,'endRowIndex':n,'startColumnIndex':6,'endColumnIndex':7},'rows':[{'values':[{'userEnteredValue':{'stringValue':str(newid)}}]}],'fields':'userEnteredValue'}})
            if rec['J']:
                data.append({'updateCells':{'range':{'sheetId':sh.id,'startRowIndex':n-1,'endRowIndex':n,'startColumnIndex':9,'endColumnIndex':10},'rows':[{'values':[{}]}],'fields':'userEnteredValue'}})
            book.batch_update({'requests':data})
            expected=row.copy();expected[3]=text;expected[6]=str(newid)
            if rec['J']:expected[9]=''
            assert rowat(sh,n)==expected and read_cell(sh,n)['textFormatRuns']==runs,'REVIEW TABLE write readback differs'
        try:
            q=await queue(chan);assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==1 and unchanged_row()
            if native_ok is not False:
                try:
                    await cli(functions.messages.EditMessageRequest(peer=chan,id=mid,message=text,entities=entities,reply_markup=styled_markup(pairs),schedule_date=d))
                except FloodWaitError: raise
                except RPCError as exc:print('NATIVE RPC',rec['route'],mid,type(exc).__name__,flush=True)
                q=await queue(chan);a=[m for m in q if m.id==mid];assert len(a)==1 and len([m for m in q if m.date==d])==1
                if await verify(a[0]) and a[0].photo.id==old.photo.id:
                    native_ok=True;table_write(mid);print('PASS NATIVE',rec['route'],rec['id'],mid,flush=True)
                    await asyncio.sleep(8);continue
                assert oldmatch(a[0]),'REVIEW native edit partial/unknown state'
                native_ok=False
            # Reuse original Drive image if available. Exact decoded Telegram bytes required.
            photo=find_photo_by_url(row[8]);assert photo and photo.getvalue()
            q=await queue(chan);assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==1 and unchanged_row()
            sent_attempt=True
            new=await send_fixed(chan,text,photo,d,entities,pairs,unchanged_row)
            newid=new.id
            q=await queue(chan); a=[m for m in q if m.id==newid]
            assert len(a)==1 and await verify(a[0]),'new copy verification failed'
            assert sum(oldmatch(m) for m in q)==1 and len([m for m in q if m.date==d])==2 and unchanged_row()
            print('NEW COPY VERIFIED',rec['route'],rec['id'],mid,newid,flush=True)
            delete_attempt=True
            res=await cli(functions.messages.DeleteScheduledMessagesRequest(peer=chan,id=[mid]))
            q=await queue(chan);a=[m for m in q if m.id==newid]
            assert ack_delete(res,mid) and not any(m.id==mid for m in q) and len(a)==1 and await verify(a[0]) and len([m for m in q if m.date==d])==1
            table_write(newid)
            print('PASS REPLACEMENT',rec['route'],rec['id'],mid,newid,'photo SHA exact, full entities, blue first and neutral second, sheet verified',flush=True)
        except Exception as exc:
            print('REVIEW',rec['route'],rec['id'],mid,newid,type(exc).__name__,str(exc) if isinstance(exc,AssertionError) else '',flush=True)
            if sent_attempt and not delete_attempt:
                print('ROLLBACK NEW ONLY',await rollback(),flush=True)
            raise
        await asyncio.sleep(10)
    await botclient.disconnect()
    await cli.disconnect()
    print('SUCCESS ALL',len(facts),flush=True)
if __name__=='__main__':
    asyncio.run(main())
