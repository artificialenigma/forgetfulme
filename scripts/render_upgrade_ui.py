#!/usr/bin/env python3
"""Render real deployed-page functions with invented data for static browser QA."""
import json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];folder=Path('/tmp/forgetfulme-upgrade-ui');folder.mkdir(exist_ok=True)
code='''import json,os
from datetime import datetime,timezone
from unittest.mock import patch
from starlette.requests import Request
from app import dashboard,wiki_routes
os.environ['ADMIN_USER']='synthetic';os.environ['ADMIN_PASSWORD']='synthetic-ui-only'
now=datetime.now(timezone.utc)
state={'services':[dict(service='worker',healthy=True,last_seen=now),dict(service='scheduler',healthy=True,last_seen=now),dict(service='crawler',healthy=True,last_seen=now,details={'state':'unavailable'})],'jobs':{'pending':0,'completed':0},'recent_jobs':[]}
questions=[dict(id='00000000-0000-0000-0000-000000000001',question='Synthetic missing launch date',state='complete',outcome='insufficient_evidence',answer='The provided records do not give a launch date.',citations=[],error=None),dict(id='00000000-0000-0000-0000-000000000002',question='Synthetic provider failure',state='failed',outcome='provider_error',answer=None,citations=[],error='Provider unavailable or invalid output. No answer was accepted.'),dict(id='00000000-0000-0000-0000-000000000003',question='Synthetic publication conflict',state='failed',outcome='publication_conflict',answer=None,citations=[],error='Answer destination is protected. Review the pending draft.')]
class Result:
 def __init__(self,sql):self.sql=sql
 def fetchall(self):return questions if 'wiki_questions' in self.sql else []
 def fetchone(self):return {'count':0,'healthy':False}
class DB:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def execute(self,sql,*args):return Result(sql)
request=Request({'type':'http','query_string':b'','headers':[]})
with patch('app.wiki_routes.connect',DB),patch('app.library.documents',return_value=[]):knowledge=wiki_routes.knowledge(request)
print(json.dumps({'diagnostic':dashboard.render(state),'outcomes':knowledge}))
'''
r=subprocess.run(['docker','run','--rm','-i','--network','none','forgetfulme-test:b89625dac753','python','-'],input=code,text=True,capture_output=True,check=True)
css=(ROOT/'app/static/dashboard.css').read_text()
for name,html in json.loads(r.stdout).items():
 html=html.replace('<link rel="stylesheet" href="/static/dashboard.css">','<style>'+css+'</style>');(folder/(name+'.html')).write_text(html)
print('Rendered synthetic diagnostic/outcome fixtures with real accepted page functions and CSS in '+str(folder))
