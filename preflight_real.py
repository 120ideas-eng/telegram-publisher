"""Read-only syntactic validation; full media, formatting and live limits are checked in publisher."""
from inline_buttons import button_config
import json
import os
import gspread
from google.oauth2.service_account import Credentials
from urllib.parse import urlparse
import re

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
        if row.get('Действие') or row.get('Статус') not in ('Готов', 'Отправляется') or row.get('Telegram ID'):
            continue
        text = str(row.get('Текст', '') or '')
        if not text.strip():
            continue
        checked += 1
        try:
            button_config(row)
            if str(row.get('Канал', '') or '').strip().lstrip('@').lower() != channel.lower():
                raise ValueError('Channel mismatch')
            link = str(row.get('Ссылка на картинку', '') or '').strip()
            if not link:
                raise ValueError('Missing image link')
            parsed = urlparse(link)
            if parsed.scheme != 'https' or parsed.netloc != 'drive.google.com' or not re.fullmatch(r'/file/d/[A-Za-z0-9_-]+(?:/view)?/?', parsed.path):
                raise ValueError('Invalid Drive image URL')
            # The actual photo and formatting are checked just before posting;
            # avoid downloading the same image twice in serial workflow.
            print(f'PREFLIGHT SYNTAX OK: sheet={sheet_id}, row={number}')
        except Exception as exc:
            failed += 1
            print(f'PREFLIGHT REVIEW: sheet={sheet_id}, row={number}, type={type(exc).__name__}')
print(f'PREFLIGHT SUMMARY: checked={checked}, review={failed}')
if checked and failed == checked:
    print('PREFLIGHT WARNING: all checked ready rows require review; publisher will reconcile independently')