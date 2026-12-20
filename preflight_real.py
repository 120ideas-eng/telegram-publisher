"""Read-only validation of ready posts across the seven real worksheets."""
import json
import os
import gspread
from google.oauth2.service_account import Credentials
from photo_drive import find_photo_by_url
from rich_text import read_cell, entity_specs

routes = (
    (840001, 'myBerlin_online'), (840002, 'HorizontHilfe'),
    (840003, 'nalogi_de'), (840004, 'saldo_de'),
    (840005, 'BerlinTour'), (840006, 'De_Ua_live'), (840007, 'BerlinFood'),
)
credentials = Credentials.from_service_account_info(
    json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),
    scopes=['https://www.googleapis.com/auth/spreadsheets'],
)
book = gspread.authorize(credentials).open_by_key(
    '1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo'
)
checked = failed = 0
for sheet_id, channel in routes:
    sheet = book.get_worksheet_by_id(sheet_id)
    rows = sheet.get_all_records(numericise_ignore=['all'])
    for number, row in enumerate(rows, start=2):
        if row.get('Статус') not in ('Готов', 'Отправляется') or row.get('Telegram ID'):
            continue
        text = str(row.get('Текст', '') or '')
        if not text.strip():
            continue
        checked += 1
        try:
            if str(row.get('Канал', '') or '').strip().lstrip('@').lower() != channel.lower():
                raise ValueError('Channel mismatch')
            link = str(row.get('Ссылка на картинку', '') or '').strip()
            if not link:
                raise ValueError('Missing image link')
            if len(text.encode('utf-16-le')) // 2 > 1024:
                raise ValueError('Caption too long')
            if find_photo_by_url(link) is None:
                raise ValueError('Image not found')
            entity_specs(read_cell(sheet, number), text)
            print(f'PREFLIGHT OK: sheet={sheet_id}, row={number}')
        except Exception as exc:
            failed += 1
            print(f'PREFLIGHT REVIEW: sheet={sheet_id}, row={number}, type={type(exc).__name__}')
print(f'PREFLIGHT SUMMARY: checked={checked}, review={failed}')
if checked and failed == checked:
    raise SystemExit('All ready rows failed preflight; publishing stopped')
