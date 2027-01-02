import ast,copy,re,os,unittest
from types import SimpleNamespace
os.environ['PHOTO_FOLDER_ID']='synthetic-no-access'
from fix_remaining31_persistent_after_wait import desired,PLAN,LABELS,u16,normalize
from rich_text import entity_specs,canonical
from telethon import types
def mock(text):
    runs=[{'startIndex':0}]
    for k,label in enumerate(LABELS):
        a=u16(text[:text.rindex(label)]);b=a+u16(label)
        runs += [{'startIndex':a,'format':{'link':{'uri':f'https://example.com/{k}'}}},{'startIndex':b}]
    runs.sort(key=lambda r:r['startIndex'])
    cell={'formattedValue':text,'textFormatRuns':runs}
    entities=[types.MessageEntityTextUrl(o,l,u) for k,o,l,u in entity_specs(cell,text)]
    row=['','','',text]
    m=SimpleNamespace(message=text,entities=entities)
    return row,cell,m
def fixture(head,footer_emoji='🐾',single=False):
    return head+'\n\n'+ '\n'.join(footer_emoji+' '+l for l in LABELS[:3])+ ('\n' if single else '\n\n')+'Берлин на ладони\nwww.myBERLIN.online\nКалендарь мероприятий'
def rec(route,id,j='',emoji=''):
    return {'route':route,'id':id,'J':j,'emoji':emoji,'links':[f'https://example.org/{i}' for i in range(4)]}
class Exact(unittest.TestCase):
    def assert_transform(self,text,record,contains):
        row,cell,m=mock(text); result,runs,entities=desired(row,cell,m,record)
        self.assertIn(contains,result)
        new=copy.deepcopy(cell);new['formattedValue']=result;new['textFormatRuns']=runs
        self.assertEqual(normalize(entities),canonical(entity_specs(new,result)))
        self.assertEqual([e.url for e in entities if isinstance(e,types.MessageEntityTextUrl)],record['links'])
        return result
    def test_series_replace(self):
        self.assert_transform(fixture('Заголовок\n\nНеделя животных. Часть 3 из 7.\n\nСодержание'),rec('nalogi_de',28),'Серия о животных. Часть 3 из 7.')
    def test_series_insert(self):
        self.assert_transform(fixture('Заголовок\n\n\nСодержание'),rec('nalogi_de',27),'Серия о животных. Часть 2 из 7.')
    def test_saturday_and_space(self):
        t=self.assert_transform(fixture('Воскресный кейс: текст',single=True),rec('saldo_de',34,'Обновить'),'Субботний кейс')
        self.assertIn('@Теперь я живу в Берлине\n\nБерлин на ладони',t)
    def test_emoji_preserves_utf16(self):
        self.assert_transform(fixture('Заголовок',footer_emoji='✈️'),rec('nalogi_de',11,emoji='💶'),'💶 @Налоги_de')
    def test_scope_and_single_bot_authorization(self):
        self.assertEqual(len(PLAN),31)
        self.assertEqual(len({(p['route'],p['id']) for p in PLAN}),31)
        self.assertEqual(len({p['site'] for p in PLAN}),31)
        self.assertEqual({p['route'] for p in PLAN},{'nalogi_de','saldo_de'})
        with open('fix_remaining31_persistent_after_wait.py',encoding='utf-8') as f: source=f.read()
        tree=ast.parse(source)
        starts=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='start']
        self.assertEqual(len(starts),1)
        self.assertIn('datetime(2027,1,2,12,55',source)
        self.assertNotIn('send_inline_photo(',source)
if __name__=='__main__':unittest.main()
