"""User-requested visible examples; isolated test channel only. Do not edit/delete existing messages."""
import asyncio, io, os, struct, sys, json, zlib
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
from telethon import TelegramClient, types, functions, utils
from telethon.sessions import StringSession
from inline_buttons import markup_matches, send_inline_photo, bot_settings

MARKER='MYBERLIN DEMO 01.01.2027'
CHANNEL='germany_ukraina'
BASE='https://myberlin.online'
def picture(n):
    pal=[((10,39,76),(42,122,198),(232,246,255)),((22,83,65),(69,172,119),(228,253,237)),((88,45,41),(222,142,78),(255,241,210))]
    bg,accent,light=pal[n%3]
    w,h=720,480
    def rgb(x,y):
        if 28<x<692 and 28<y<452:
            if 65<x<655 and 65<y<415:
                if ((x-210)**2+(y-240)**2)<87**2 or ((x-470)**2+(y-240)**2)<63**2: return light
                if n==1 and 200<x<520 and 170<y<310: return accent
                if 320<x<400 and 110<y<370: return accent
            if (x+y+n*120)%240 < 22:return accent
        return bg
    def chunk(t,b):
        return struct.pack('!I',len(b))+t+b+struct.pack('!I',zlib.crc32(t+b)&0xffffffff)
    data=b''.join(b'\0'+b''.join(bytes(rgb(x,y)) for x in range(w)) for y in range(h))
    f=io.BytesIO(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))
    f.name=f'demo-{n}.png'
    return f
def sig(entities):
    return sorted((type(e).__name__,e.offset,e.length,getattr(e,'url','')) for e in entities or [])

def bot_call(token,method,data=None,files=None):
    import requests
    try:
        res=requests.post('https://api.telegram.org/bot'+token+'/'+method,data=data or {},files=files,timeout=25)
        body=res.json()
        if body.get('ok'): return body['result']
        print('BOT API:',method,'HTTP',res.status_code,'code',body.get('error_code'),'description',str(body.get('description',''))[:180])
        return None
    except Exception as exc:
        # Never print exception details or request URL containing bot token.
        print('BOT API transport:',method,type(exc).__name__)
        return None

def pdf_file():
    stream=b"BT /F1 18 Tf 50 770 Td (MYBERLIN - TEST DOCUMENT) Tj 0 -35 Td /F1 12 Tf (Example attachment inside a Telegram article.) Tj ET"
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    out=b"%PDF-1.4\n"; offsets=[0]
    for i,ob in enumerate(objs,1):
        offsets.append(len(out));out+=str(i).encode()+b" 0 obj\n"+ob+b"\nendobj\n"
    pos=len(out);out+=b"xref\n0 6\n0000000000 65535 f \n"+b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets[1:])+b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(pos).encode()+b"\n%%EOF\n"
    return out

async def main():
    token,name=bot_settings()
    assert name=='myberlin_media_bot'
    user=TelegramClient(StringSession(os.environ['TELEGRAM_SESSION']),int(os.environ['TELEGRAM_API_ID']),os.environ['TELEGRAM_API_HASH'])
    try:
        await user.connect()
        assert await user.is_user_authorized()
        entity=await user.get_entity(CHANNEL)
        assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or '').lower()==CHANNEL
        peer=await user.get_input_entity(entity)
        history=await user.get_messages(peer,limit=60)
        for msg in history:
            if MARKER+' | 11' in (msg.message or ''):
                print('DEMO DATETIME EXISTING',msg.id,[(type(e).__name__,getattr(e,'date',None),getattr(e,'offset',None)) for e in msg.entities or []],flush=True)
        mark=MARKER+' | 12'
        opts=[{'text':'Вариант '+str(i+1),'media':{'type':'photo','media':'attach://opt'+str(i)}} for i in range(3)]
        assert not any(isinstance(m.media,types.MessageMediaPoll) and mark in str(m.media.poll.question) for m in history)
        result=bot_call(token,'sendPoll',{'chat_id':'@'+CHANNEL,'question':mark+'\nКакой вариант оформления нравится больше?','description':'Тест: картинки в ответах, несколько вариантов, случайный порядок и ограничение срока.','options':json.dumps(opts),'type':'regular','allows_multiple_answers':'true','allows_revoting':'true','shuffle_options':'true','open_period':3600,'disable_notification':'true'},files={f'opt{i}':(f'opt{i}.png',picture(i),'image/png') for i in range(3)})
        if result:
            poll=result.get('poll',{})
            print('DEMO PHOTO POLL',result['message_id'],'option media',[bool(x.get('media')) for x in poll.get('options',[])],'multiple',poll.get('allows_multiple_answers'),'revote',poll.get('allows_revoting'),'open_period',poll.get('open_period'),flush=True)
        mark=MARKER+' | 13'
        assert not any(mark in (m.message or '') or mark in str(getattr(m,'rich_message',None)) for m in history)
        html=('<h1>'+mark+'</h1><p>Мини-статья: учебный пример, не реальная публикация.</p>'
          '<p>Содержание: <a href="#calculation">Пример расчёта</a> · <a href="#file">Скачать файл</a></p>'
          '<h2>Памятка</h2><ol><li>Проверьте исходные данные.</li><li>Определите сумму.</li><li>Сохраните документ.</li></ol>'
          '<a name="calculation"></a><h2>Пример расчёта</h2><p>Условная ставка <mark>19%</mark>:</p><tg-math-block>100\\times 0.19=19</tg-math-block>'
          '<p>Пример математической записи: X<sup>2</sup> и X<sub>1</sub>.</p>'
          '<a name="file"></a><h2>Файл внутри статьи</h2><figure><tg-document src="tg://document?id=sample"/><figcaption>Скачиваемый тестовый PDF</figcaption></figure>'
          '<footer>Учебная демонстрация возможностей Telegram.</footer>')
        rich={'html':html,'media':[{'id':'sample','media':{'type':'document','media':'attach://sample'}}]}
        result=bot_call(token,'sendRichMessage',{'chat_id':'@'+CHANNEL,'rich_message':json.dumps(rich,ensure_ascii=False),'disable_notification':'true'},files={'sample':('myberlin-test.pdf',pdf_file(),'application/pdf')})
        if result:
            blocks=result.get('rich_message',{}).get('blocks',[])
            print('DEMO INLINE FILE',result['message_id'],'blocks',[b.get('type') for b in blocks],flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
