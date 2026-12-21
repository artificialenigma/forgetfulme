"""No-evidence, abstention, invalid-output, publication and pause acceptance."""
import json,tempfile,uuid
from pathlib import Path
from unittest.mock import patch
from app.db import connect,require_isolated_test
from app import wiki,library
require_isolated_test()
config={'enabled':True,'context_size':8192,'max_tokens':1400,'provider':'synthetic','model':'fixture'}
def question():
 q=uuid.uuid4()
 with connect() as db:db.execute("INSERT INTO wiki_questions(id,question,scope) VALUES (%s,'What is the synthetic orchard launch date?','all')",(q,))
 return q

def outcome(q):
 with connect() as db:return db.execute('SELECT state,outcome,answer,citations,error FROM wiki_questions WHERE id=%s',(q,)).fetchone()

with tempfile.TemporaryDirectory() as d:
 vault=Path(d);(vault/'orchard.md').write_text('---\ntitle: Synthetic orchard\n---\n# Synthetic orchard\nThe synthetic orchard grows pears. No launch date is recorded.\n')
 library.scan(vault)
 with connect() as db:db.execute("UPDATE wiki_questions SET state='failed' WHERE state='pending'")
 with patch('app.ai_provider.settings',return_value=config):
  q=question()
  with patch('app.library.search',return_value=[]),patch('app.wiki.ollama_chat') as chat:assert wiki.answer_one(vault);chat.assert_not_called()
  assert outcome(q)['outcome']=='insufficient_evidence' and outcome(q)['citations']==[]
  q=question()
  with patch('app.wiki.ollama_chat',return_value=json.dumps({'outcome':'insufficient_evidence','answer':'The launch date is not stated.','source_ids':[]})):assert wiki.answer_one(vault)
  assert outcome(q)['state']=='complete' and outcome(q)['outcome']=='insufficient_evidence'
  assert not (vault/wiki.WIKI/'queries'/f'{q}.md').exists()
  for response in ['invalid-json',json.dumps({'outcome':'answered','answer':'Invented date','source_ids':[]}),json.dumps({'outcome':'insufficient_evidence','answer':'Missing date','source_ids':['invented']}),json.dumps({'outcome':'answered','answer':'Duplicate evidence','source_ids':['chunk-1','chunk-1']})]:
   q=question()
   with patch('app.wiki.ollama_chat',return_value=response):assert wiki.answer_one(vault)
   assert outcome(q)['state']=='failed' and outcome(q)['outcome']=='provider_error' and not outcome(q)['citations']
  q=question()
  def supported(messages,schema):
   import re
   ids=re.findall(r'SOURCE ID: (chunk-\d+)',messages[1]['content']);assert ids
   return json.dumps({'outcome':'answered','answer':'The orchard grows pears.','source_ids':[ids[0]]})
  with patch('app.wiki.ollama_chat',side_effect=supported):assert wiki.answer_one(vault)
  assert outcome(q)['outcome']=='answered' and len(outcome(q)['citations'])==1
  q=question()
  with patch('app.wiki.ollama_chat',side_effect=supported),patch('app.wiki.atomic_note',return_value=False):assert wiki.answer_one(vault)
  assert outcome(q)['outcome']=='publication_conflict'
 q=question()
 with patch('app.ai_provider.settings',return_value={'enabled':False}),patch('app.wiki.ollama_chat') as chat:assert not wiki.answer_one(vault);chat.assert_not_called()
 assert outcome(q)['state']=='pending'
 with connect() as db:db.execute("UPDATE wiki_questions SET state='failed' WHERE id=%s",(q,))
print('PASS structured answered/abstention/provider/publication outcomes and pause; synthetic providers only')

# Real authenticated UI and retry semantics, with no inference worker running.
import os,re,http.cookiejar,urllib.request,urllib.parse,urllib.error
base=os.environ['FM_TEST_BASE_URL'];assert base=='http://test-web:8000'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(base+'/login') as response:csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',response.read().decode())[1]
client.open(base+'/login',data=urllib.parse.urlencode(dict(username=os.environ['ADMIN_USER'],password=os.environ['ADMIN_PASSWORD'],csrf=csrf)).encode()).close()
with client.open(base+'/vault/wiki') as response:body=response.read().decode()
assert 'Insufficient evidence' in body and 'Provider error' in body and 'Publication conflict' in body
csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',body)[1]
retry=uuid.uuid4()
with connect() as db:db.execute("INSERT INTO wiki_questions(id,question,scope,state,outcome,error) VALUES (%s,'Synthetic provider retry','all','failed','provider_error','Synthetic provider failure')",(retry,))
for token,expected in [('invalid',403),(csrf,409)]:
 try:client.open(base+f'/vault/wiki/questions/{retry}/retry',data=urllib.parse.urlencode({'csrf':token}).encode());raise AssertionError('Retry accepted invalid/paused request')
 except urllib.error.HTTPError as error:assert error.code==expected
with connect() as db:db.execute('UPDATE ai_settings SET enabled=true WHERE id=1')
try:
 client.open(base+f'/vault/wiki/questions/{retry}/retry',data=urllib.parse.urlencode({'csrf':csrf}).encode()).close()
 assert outcome(retry)['state']=='pending' and outcome(retry)['outcome']=='pending'
finally:
 with connect() as db:db.execute('UPDATE ai_settings SET enabled=false WHERE id=1');db.execute("UPDATE wiki_questions SET state='failed' WHERE id=%s",(retry,))
print('PASS signed-in outcome labels, CSRF/pause retry rejection and authorized provider retry queue')
