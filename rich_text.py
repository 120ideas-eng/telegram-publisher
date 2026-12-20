"""Translate Google Sheets rich text into Telegram UTF-16 entity specifications."""
from urllib.parse import urlparse


class RichTextError(ValueError):
    pass


def entity_specs(cell, expected_text):
    if cell.get('chipRuns'):
        raise RichTextError('Unsupported smart chips')
    actual = cell.get('formattedValue', '')
    if actual != expected_text:
        raise RichTextError('Text changed during processing')
    unit_bytes = expected_text.encode('utf-16-le')
    total = len(unit_bytes) // 2
    base = cell.get('effectiveFormat', {}).get('textFormat', {})
    runs = cell.get('textFormatRuns') or []
    base_link = (base.get('link') or {}).get('uri')
    if not runs and not base_link:
        base_link = cell.get('hyperlink')
    runs = list(runs)
    if not runs or runs[0].get('startIndex', 0) != 0:
        runs.insert(0, {'startIndex': 0})
    offsets = [run.get('startIndex', 0) for run in runs] + [total]
    if any(not isinstance(i, int) or i < 0 or i > total for i in offsets):
        raise RichTextError('Invalid formatting offset')
    if any(a >= b for a, b in zip(offsets, offsets[1:])) and total:
        raise RichTextError('Invalid formatting ranges')
    for offset in offsets:
        try:
            unit_bytes[:offset * 2].decode('utf-16-le')
        except UnicodeDecodeError as exc:
            raise RichTextError('Formatting splits an emoji') from exc
    specs = []
    for index, run in enumerate(runs):
        start, end = offsets[index:index + 2]
        if start == end:
            continue
        fmt = run.get('format') or {}
        for field, kind in (('bold', 'bold'), ('italic', 'italic'),
                            ('underline', 'underline'), ('strikethrough', 'strike')):
            if fmt.get(field, base.get(field, False)):
                specs.append((kind, start, end - start, ''))
        link = (fmt.get('link') or {}).get('uri') or base_link
        if link:
            if urlparse(link).scheme.lower() not in ('http', 'https', 'tg'):
                raise RichTextError('Unsupported link scheme')
            specs.append(('link', start, end - start, link))
    return specs


def read_cell(sheet, number):
    title = sheet.title.replace("'", "''")
    metadata = sheet.spreadsheet.fetch_sheet_metadata({
        'ranges': f"'{title}'!D{number}",
        'includeGridData': True,
        'fields': 'sheets(properties(sheetId),data(rowData(values(formattedValue,effectiveFormat(textFormat),textFormatRuns,hyperlink,chipRuns))))',
    })
    sheets = metadata.get('sheets', [])
    matching = [item for item in sheets if item.get('properties', {}).get('sheetId') == sheet.id]
    if len(matching) != 1:
        raise RichTextError('Worksheet metadata missing')
    try:
        return matching[0]['data'][0]['rowData'][0]['values'][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise RichTextError('Text cell metadata missing') from exc


def canonical(specs):
    groups = {}
    for kind, offset, length, url in specs:
        if length <= 0:
            continue
        groups.setdefault((kind, url), []).append((offset, offset + length))
    normalized = []
    for (kind, url), intervals in groups.items():
        merged = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        normalized.extend((kind, start, end - start, url) for start, end in merged)
    return tuple(sorted(normalized))
