import sys
sys.path.insert(0, '.')
from rich_text import entity_specs, canonical, RichTextError

text = '😀Bold link!'
cell = {
    'formattedValue': text,
    'effectiveFormat': {'textFormat': {'bold': False, 'italic': False}},
    'textFormatRuns': [
        {'startIndex': 0}, {'startIndex': 2, 'format': {'bold': True}},
        {'startIndex': 6},
        {'startIndex': 7, 'format': {'italic': True, 'link': {'uri': 'https://example.com'}}},
        {'startIndex': 11},
    ],
}
assert entity_specs(cell, text) == [
    ('bold', 2, 4, ''), ('italic', 7, 4, ''),
    ('link', 7, 4, 'https://example.com'),
]
assert canonical([('bold', 0, 2, ''), ('bold', 2, 2, '')]) == canonical([('bold', 0, 4, '')])
for changed in (
    {**cell, 'formattedValue': 'other'},
    {**cell, 'chipRuns': [{'startIndex': 0}]},
    {**cell, 'textFormatRuns': [{'startIndex': 1}]},
):
    try:
        entity_specs(changed, text)
    except RichTextError:
        pass
    else:
        raise AssertionError('Unsafe formatting accepted')
print('✓ Проверены эмодзи, оформление, ссылки и защита от изменённых данных')
