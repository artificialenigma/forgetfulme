"""Isolated pairing, delivery idempotence and revocation acceptance."""
import http.cookiejar
import json
import re
import os
from app.db import connect,require_isolated_test
require_isolated_test()
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

env=os.environ
base=env['FM_TEST_BASE_URL'];assert base=='http://test-web:8000'
with connect() as db:db.execute('UPDATE ingestion_controls SET visits_enabled=true WHERE id=1')
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def read(path, data=None):
    return client.open(base+path, data=data,timeout=10).read().decode()
def post(path, data):
    return read(path, urllib.parse.urlencode(data).encode())
csrf = re.search(r'name="csrf" value="([a-f0-9]+)"',read('/login'))[1]
post('/login',{'csrf':csrf,'username':env['ADMIN_USER'],'password':env['ADMIN_PASSWORD']})
csrf = re.search(r'name="csrf" type="hidden" value="([a-f0-9]+)"',read('/devices'))[1]
name='Synthetic add-on smoke test'
token=re.search(r'<code>([^<]+)</code>',post('/devices',{'csrf':csrf,'name':name}))[1]
try:
    devices=read('/devices')
    device_id=re.search(r'/devices/([a-f0-9-]+)/revoke',devices)[1]
    # Identify this device by its row rather than depending on creation order.
    row=next(row for row in devices.split('<tr>') if name in row)
    device_id=re.search(r'/devices/([a-f0-9-]+)/revoke',row)[1]
    visit={'event_id':'synthetic-1','url':'https://example.com/addon-test','title':'Synthetic visit','visited_at':datetime.now(timezone.utc).isoformat()}
    def ingest(payload, bearer=token, expected=200):
        req=urllib.request.Request(base+'/api/history/visits',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+bearer})
        try:
            with urllib.request.urlopen(req,timeout=10) as response:
                assert response.status==expected
                return json.load(response)
        except urllib.error.HTTPError as error:
            assert error.code==expected, (error.code,error.read())
    assert ingest({'visits':[visit]})['inserted']==1
    assert ingest({'visits':[visit]})['inserted']==0
    ingest({'visits':[visit]},bearer='invalid',expected=401)
    ingest({'visits':[{**visit,'url':'javascript:alert(1)'}]},expected=422)
    ingest({'visits':[visit]*101},expected=422)
    assert 'Synthetic visit' in read('/history')
    post('/devices/'+device_id+'/revoke',{'csrf':csrf})
    ingest({'visits':[visit]},expected=401)
    print('Pairing, ingestion, deduplication, URL validation, batch limits, history display and revocation passed')
finally:
    with connect() as db:
        db.execute("DELETE FROM browser_visits WHERE device_id=%s",(device_id,))
        db.execute("DELETE FROM browser_devices WHERE id=%s",(device_id,))
        db.execute("DELETE FROM page_captures WHERE url='https://example.com/addon-test'")
        db.execute('UPDATE ingestion_controls SET visits_enabled=NULL WHERE id=1')
