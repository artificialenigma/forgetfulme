"""Isolated checks for history search, the day view and manual day notes."""
import hashlib
import http.cookiejar
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from app.db import connect, require_isolated_test

require_isolated_test()
env = os.environ
base = env['FM_TEST_BASE_URL']
assert base == 'http://test-web:8000', 'Refusing a non-isolated HTTP target'
LOCAL = ZoneInfo('Indian/Maldives')

# Unauthenticated pages redirect to login.
with urllib.request.urlopen(base + '/day', timeout=10) as response:
    assert '/login?next=/day' in response.url

client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def read(path, data=None):
    return client.open(base + path, data=data, timeout=10).read().decode()
def post(path, data):
    return read(path, urllib.parse.urlencode(data).encode())
def status(path, data):
    try:
        client.open(base + path, data=urllib.parse.urlencode(data).encode(), timeout=10).close()
        return 200
    except urllib.error.HTTPError as error:
        return error.code
csrf = re.search(r'name="csrf" value="([a-f0-9]+)"', read('/login'))[1]
post('/login', {'csrf': csrf, 'username': env['ADMIN_USER'], 'password': env['ADMIN_PASSWORD']})

token = secrets.token_urlsafe(32)
device = uuid.uuid4()
marker = 'tl' + secrets.token_hex(4)
yesterday = datetime.now(LOCAL).replace(hour=10, minute=15, second=0, microsecond=0) - timedelta(days=1)
day = yesterday.date().isoformat()
other_day = (yesterday - timedelta(days=3)).date().isoformat()
with connect() as db:
    db.execute('INSERT INTO browser_devices(id,name,token_hash) VALUES (%s,%s,%s)', (device, 'Timeline fixture', hashlib.sha256(token.encode()).hexdigest()))
    visits = [
        ('a', f'https://invoices.example.com/{marker}/march', f'March invoice {marker}', yesterday),
        ('b', f'https://invoices.example.com/{marker}/march', f'March invoice {marker}', yesterday + timedelta(seconds=30)),
        ('c', 'https://docs.example.org/guide_100%', f'Docs guide {marker}', yesterday + timedelta(hours=2)),
        ('d', 'https://news.example.net/story', f'Old story {marker}', yesterday - timedelta(days=3)),
    ]
    for event, url, title, moment in visits:
        db.execute('INSERT INTO browser_visits(device_id,event_id,url,title,visited_at) VALUES (%s,%s,%s,%s,%s)', (device, event, url, title, moment))
try:
    # History search: words are ANDed across title/url and LIKE wildcards are literal.
    page = read('/history?' + urllib.parse.urlencode({'q': f'{marker} invoice'}))
    assert '2 matching visits' in page and 'March invoice' in page and 'Docs guide' not in page
    assert 'Docs guide' in read('/history?' + urllib.parse.urlencode({'q': f'{marker} 100%'}))
    assert 'No visits match' in read('/history?' + urllib.parse.urlencode({'q': f'{marker} 100_x'}))
    # Date range filter.
    page = read('/history?' + urllib.parse.urlencode({'q': marker, 'from': day, 'to': day}))
    assert '3 matching visits' in page and 'Old story' not in page
    page = read('/history?' + urllib.parse.urlencode({'q': marker, 'from': other_day, 'to': other_day}))
    assert '1 matching visit of' in page and 'Old story' in page
    assert f'href="/day?date={other_day}"' in page  # dates link to the day view
    try:
        read('/history?from=nope')
        raise AssertionError('Invalid date accepted')
    except urllib.error.HTTPError as error:
        assert error.code == 400

    # Notes through the API.
    def api(payload, bearer=token):
        request = urllib.request.Request(base + '/api/notes', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + bearer})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, None
    code, created = api({'body': f'Phone call about {marker} <b>printer</b>', 'noted_at': (yesterday + timedelta(minutes=5)).isoformat()})
    assert code == 200 and created['id']
    assert api({'body': 'x'}, bearer='wrong')[0] == 401
    assert api({'body': 'x', 'noted_at': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})[0] == 422
    assert api({'body': ''})[0] == 422

    # Day view merges visits and notes, collapses repeats, escapes note text.
    page = read('/day?date=' + day)
    assert 'March invoice' in page and '×2' in page and 'Docs guide' in page and 'Old story' not in page
    assert '&lt;b&gt;printer&lt;/b&gt;' in page and '<b>printer</b>' not in page
    assert page.index('Phone call') > page.index('10:00') and page.index('Docs guide') > page.index('Phone call')
    assert 'invoices.example.com' in page  # most-visited sidebar
    assert 'href="/day" class="active" aria-current="page"' in page
    filtered = read('/day?' + urllib.parse.urlencode({'date': day, 'q': 'docs.example.org'}))
    assert 'Docs guide' in filtered and 'March invoice' not in filtered and 'Phone call' not in filtered
    # Notes appear in history search too.
    assert 'Your notes matching this search' in read('/history?' + urllib.parse.urlencode({'q': f'{marker} phone'}))

    # Web form: add and delete with CSRF.
    form_csrf = re.search(r'name="csrf" value="([a-f0-9]+)"', page)[1]
    assert status('/day/notes', {'csrf': 'bad', 'date': day, 'time': '13:00', 'body': 'nope'}) == 403
    assert status('/day/notes', {'csrf': form_csrf, 'date': day, 'time': '13:00', 'body': '   '}) == 400
    future = (datetime.now(LOCAL) + timedelta(days=1)).date().isoformat()
    assert status('/day/notes', {'csrf': form_csrf, 'date': future, 'time': '13:00', 'body': 'future'}) == 400
    page = post('/day/notes', {'csrf': form_csrf, 'date': day, 'time': '13:00', 'body': f'Lunch with {marker} team'})
    assert 'Lunch with' in page and '2 notes' in page
    note_id = re.search(r'/day/notes/(\d+)/delete', page.split('Lunch with')[1])[1]
    assert status(f'/day/notes/{note_id}/delete', {'csrf': 'bad', 'date': day}) == 403
    page = post(f'/day/notes/{note_id}/delete', {'csrf': form_csrf, 'date': day})
    assert 'Lunch with' not in page and '1 note' in page and '1 notes' not in page
    print('History search (AND terms, literal wildcards, date range), day view (merge, collapse, filter, escaping), notes API/form/CSRF/delete passed')
finally:
    with connect() as db:
        db.execute('DELETE FROM day_notes WHERE body LIKE %s', ('%' + marker + '%',))
        db.execute('DELETE FROM page_captures WHERE url LIKE %s', ('%' + marker + '%',))
        db.execute('DELETE FROM browser_visits WHERE device_id=%s', (device,))
        db.execute('DELETE FROM browser_devices WHERE id=%s', (device,))
