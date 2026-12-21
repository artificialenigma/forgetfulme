"""History search, a per-day timeline and manual day notes."""
import hashlib
import html
import secrets
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import parse_qs, urlencode, urlsplit
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from app.auth import COOKIE, signature
from app.browser_history import admin
from app.db import connect
from app.layout import render_page

router = APIRouter()
LOCAL = ZoneInfo('Indian/Maldives')
PAGE_SIZE = 50
DAY_LIMIT = 3000
NOTE_LIMIT = 10_000
MAX_TERMS = 8


def csrf(request):
    return signature('timeline:' + request.cookies.get(COOKIE, ''))


async def read_form(request):
    body = await request.body()
    if len(body) > 64 * 1024:
        raise HTTPException(413, 'Form too large')
    data = {key: values[0] for key, values in parse_qs(body.decode(), keep_blank_values=True).items()}
    if not secrets.compare_digest(data.get('csrf', '').encode(), csrf(request).encode()):
        raise HTTPException(403, 'Reload this page and try again')
    return data


def parse_day(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(400, 'Dates must look like 2026-12-21')


def day_bounds(day):
    start = datetime.combine(day, time.min, LOCAL)
    return start, start + timedelta(days=1)


def today():
    return datetime.now(LOCAL).date()


def like(word):
    return '%' + word.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'


def terms(q):
    return [word for word in q.split() if word][:MAX_TERMS]


def filters(q, start_day, end_day, text_columns, time_column):
    """Every search word must appear in one of the text columns (AND across words)."""
    clauses, params = [], []
    for word in terms(q):
        pattern = like(word)
        clauses.append('(' + ' OR '.join(f'{column} ILIKE %s' for column in text_columns) + ')')
        params += [pattern] * len(text_columns)
    if start_day:
        clauses.append(f'{time_column} >= %s')
        params.append(day_bounds(start_day)[0])
    if end_day:
        clauses.append(f'{time_column} < %s')
        params.append(day_bounds(end_day)[1])
    return (' WHERE ' + ' AND '.join(clauses) if clauses else ''), params


def plural(n, word):
    return f'{n:,} {word}' + ('' if n == 1 else 's')


def local(moment):
    return moment.astimezone(LOCAL)


def host_of(url):
    return urlsplit(url).hostname or 'Website'


def day_link(moment, label=None):
    day = local(moment).date().isoformat()
    return f'<a href="/day?date={day}" title="Open this day">{html.escape(label or day)}</a>'


# ---------------------------------------------------------------- History search

@router.get('/history', dependencies=[Depends(admin)])
def history(page_number: int = Query(1, alias='page', ge=1, le=1_000_000), q: str = Query('', max_length=500),
            start: str = Query('', alias='from', max_length=10), end: str = Query('', alias='to', max_length=10)):
    q = ' '.join(q.split())
    start_day, end_day = parse_day(start), parse_day(end)
    if start_day and end_day and start_day > end_day:
        start_day, end_day = end_day, start_day
    searching = bool(q or start_day or end_day)
    where, params = filters(q, start_day, end_day, ('v.title', 'v.url'), 'v.visited_at')
    with connect() as db:
        stats = db.execute('SELECT count(*) AS n,count(*) FILTER (WHERE obsidian_exported_at IS NULL) AS pending FROM browser_visits').fetchone()
        count = db.execute('SELECT count(*) AS n FROM browser_visits v' + where, params).fetchone()['n'] if searching else stats['n']
        pages = max(1, (count + PAGE_SIZE - 1) // PAGE_SIZE)
        current = min(page_number, pages)
        rows = db.execute('SELECT v.url,v.title,v.visited_at,d.name FROM browser_visits v JOIN browser_devices d ON d.id=v.device_id'
                          + where + ' ORDER BY visited_at DESC,v.id DESC LIMIT %s OFFSET %s', params + [PAGE_SIZE, (current - 1) * PAGE_SIZE]).fetchall()
        notes = []
        if searching and current == 1:
            note_where, note_params = filters(q, start_day, end_day, ('body',), 'noted_at')
            notes = db.execute('SELECT id,body,noted_at FROM day_notes' + note_where + ' ORDER BY noted_at DESC LIMIT 20', note_params).fetchall()
    from app.history_view import render_history
    query = {key: value for key, value in (('q', q), ('from', start_day.isoformat() if start_day else ''), ('to', end_day.isoformat() if end_day else '')) if value}
    return HTMLResponse(render_history(rows, count, current, pages, stats['pending'], query=query, notes=notes, total_stored=stats['n']))


# ---------------------------------------------------------------- Day view

def collapse(visits):
    """Merge back-to-back visits to the same page so reloads don't flood the timeline."""
    merged = []
    for row in visits:
        if merged and merged[-1]['url'] == row['url']:
            merged[-1]['repeats'] += 1
            continue
        merged.append({**row, 'repeats': 1})
    return merged


def render_day(request, day, visits, notes, truncated, q):
    token = csrf(request)
    now = datetime.now(LOCAL)
    is_today = day == now.date()
    hosts = Counter(host_of(row['url']) for row in visits)
    timeline = [('visit', row['visited_at'], row) for row in collapse(visits)] + [('note', row['noted_at'], row) for row in notes]
    timeline.sort(key=lambda item: (item[1], 0 if item[0] == 'note' else 1))
    hours, current_hour = [], None
    for kind, moment, row in timeline:
        hour = local(moment).hour
        if hour != current_hour:
            if current_hour is not None:
                hours.append('</ol></section>')
            hours.append(f'<section class="day-hour"><h3>{hour:02d}:00</h3><ol class="day-events">')
            current_hour = hour
        stamp = f'<time datetime="{moment.isoformat()}">{local(moment).strftime("%H:%M")}</time>'
        if kind == 'note':
            body = html.escape(row['body']).replace('\n', '<br>')
            hours.append(f'''<li class="day-event note">{stamp}<div class="day-event-body"><span class="badge note-badge">Note</span><p>{body}</p></div><form method="post" action="/day/notes/{row['id']}/delete" class="day-delete"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="date" value="{day.isoformat()}"><button type="submit" class="link-button" aria-label="Delete note from {local(moment).strftime('%H:%M')}">Delete</button></form></li>''')
        else:
            url = html.escape(row['url'], quote=True)
            host = host_of(row['url'])
            title = row['title'] or host
            repeat = f' <span class="day-repeat">×{row["repeats"]}</span>' if row['repeats'] > 1 else ''
            hours.append(f'''<li class="day-event visit">{stamp}<div class="day-event-body"><a href="{url}" target="_blank" rel="noopener noreferrer" title="{url}">{html.escape(title)}</a>{repeat}<span class="day-host">{html.escape(host)} · {html.escape(row['name'])}</span></div></li>''')
    if current_hour is not None:
        hours.append('</ol></section>')
    filtered = ' matching your filter' if q else ''
    empty = f'<div class="empty"><h2>Nothing recorded{filtered}</h2><p>Visits from your browsers and notes you add appear here.</p></div>'
    top = ''.join(f'<li><a href="/day?{urlencode({"date": day.isoformat(), "q": host})}">{html.escape(host)}</a><span>{n}</span></li>' for host, n in hosts.most_common(8))
    default_time = now.strftime('%H:%M') if is_today else '09:00'
    previous, following = day - timedelta(days=1), day + timedelta(days=1)
    next_button = f'<a class="button" href="/day?date={following.isoformat()}" rel="next">Next day →</a>' if following <= now.date() else '<span class="button disabled">Next day →</span>'
    warning = f'<p class="footnote">Showing the first {DAY_LIMIT:,} visits of this day. Use the filter to narrow it down.</p>' if truncated else ''
    body = f'''<div class="heading"><div><p class="eyebrow">YOUR DIGITAL DAY</p><h1>{day.strftime('%A, %d %B %Y')}</h1><p class="subtitle">{plural(len(visits), 'visit')} · {plural(len(notes), 'note')}{filtered}</p></div>
<div class="day-nav"><a class="button" href="/day?date={previous.isoformat()}" rel="prev">← Previous day</a><a class="button" href="/day">Today</a>{next_button}</div></div>
<form class="day-jump panel" method="get" action="/day"><label>Day<input type="date" name="date" value="{day.isoformat()}" max="{now.date().isoformat()}"></label><label>Filter this day<input type="search" name="q" value="{html.escape(q, quote=True)}" placeholder="site, title or note text" maxlength="200"></label><button type="submit">Show</button>{'<a class="button" href="/day?date=' + day.isoformat() + '">Clear filter</a>' if q else ''}</form>
<div class="day-grid"><section class="panel day-timeline" aria-label="Timeline">{''.join(hours) or empty}{warning}</section>
<aside class="day-side"><section class="panel day-note-form"><h2>Add a note</h2><p>For things that happened off-screen: a call, a meeting, an idea.</p><form method="post" action="/day/notes"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="date" value="{day.isoformat()}"><label for="note-body">Note</label><textarea id="note-body" name="body" rows="4" required maxlength="{NOTE_LIMIT}" placeholder="e.g. Call with the accountant about taxes"></textarea><label for="note-time">Time</label><input id="note-time" type="time" name="time" value="{default_time}" required><button type="submit">Save note</button></form></section>
<section class="panel day-top"><h2>Most visited</h2>{'<ol>' + top + '</ol>' if top else '<p>No visits this day.</p>'}</section></aside></div>'''
    return render_page(body, 'Day view', '/day', show_heading=False)


@router.get('/day', dependencies=[Depends(admin)])
def day_view(request: Request, day_value: str = Query('', alias='date', max_length=10), q: str = Query('', max_length=200)):
    day = parse_day(day_value, today())
    q = ' '.join(q.split())
    start, end = day_bounds(day)
    visit_where, visit_params = filters(q, None, None, ('v.title', 'v.url'), 'v.visited_at')
    note_where, note_params = filters(q, None, None, ('body',), 'noted_at')
    joiner = ' AND ' if visit_where else ' WHERE '
    note_joiner = ' AND ' if note_where else ' WHERE '
    with connect() as db:
        visits = db.execute('SELECT v.url,v.title,v.visited_at,d.name FROM browser_visits v JOIN browser_devices d ON d.id=v.device_id'
                            + visit_where + joiner + 'v.visited_at >= %s AND v.visited_at < %s ORDER BY v.visited_at,v.id LIMIT %s',
                            visit_params + [start, end, DAY_LIMIT + 1]).fetchall()
        notes = db.execute('SELECT id,body,noted_at FROM day_notes' + note_where + note_joiner + 'noted_at >= %s AND noted_at < %s ORDER BY noted_at,id',
                           note_params + [start, end]).fetchall()
    truncated = len(visits) > DAY_LIMIT
    return HTMLResponse(render_day(request, day, visits[:DAY_LIMIT], notes, truncated, q))


# ---------------------------------------------------------------- Manual notes

def clean_body(value):
    value = (value or '').replace('\r\n', '\n').strip()
    if not value:
        raise HTTPException(400, 'Write something in the note')
    if len(value) > NOTE_LIMIT:
        raise HTTPException(400, f'Notes can be up to {NOTE_LIMIT:,} characters')
    return value


@router.post('/day/notes', dependencies=[Depends(admin)])
async def add_note(request: Request):
    data = await read_form(request)
    day = parse_day(data.get('date'), today())
    try:
        moment = datetime.combine(day, time.fromisoformat(data.get('time') or '09:00'), LOCAL)
    except ValueError:
        raise HTTPException(400, 'Time must look like 14:30')
    if moment > datetime.now(LOCAL) + timedelta(minutes=5):
        raise HTTPException(400, 'Notes cannot be dated in the future')
    with connect() as db:
        db.execute("INSERT INTO day_notes(body,noted_at,source) VALUES (%s,%s,'web')", (clean_body(data.get('body')), moment))
    return RedirectResponse(f'/day?date={day.isoformat()}', status_code=303)


@router.post('/day/notes/{note_id}/delete', dependencies=[Depends(admin)])
async def delete_note(note_id: int, request: Request):
    data = await read_form(request)
    day = parse_day(data.get('date'), today())
    with connect() as db:
        db.execute('DELETE FROM day_notes WHERE id=%s', (note_id,))
    return RedirectResponse(f'/day?date={day.isoformat()}', status_code=303)


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=NOTE_LIMIT)
    noted_at: datetime | None = None

    @field_validator('noted_at')
    @classmethod
    def valid_time(cls, value):
        if value is not None and (value.tzinfo is None or value.timestamp() < 0
                                  or value.timestamp() > datetime.now(timezone.utc).timestamp() + 300):
            raise ValueError('noted_at needs a timezone and cannot be in the future')
        return value


@router.post('/api/notes')
def api_note(note: NoteIn, request: Request):
    """Add a note with a device token, e.g. from an Apple Shortcut or a script."""
    auth = request.headers.get('authorization', '')
    if not auth.startswith('Bearer ') or len(auth) > 256:
        raise HTTPException(401, 'Device token required')
    digest = hashlib.sha256(auth[7:].encode()).hexdigest()
    with connect() as db:
        device = db.execute('SELECT id,name FROM browser_devices WHERE token_hash=%s AND NOT revoked', (digest,)).fetchone()
        if not device:
            raise HTTPException(401, 'Invalid or revoked device token')
        row = db.execute('INSERT INTO day_notes(body,noted_at,source) VALUES (%s,%s,%s) RETURNING id,noted_at',
                         (clean_body(note.body), note.noted_at or datetime.now(timezone.utc), device['name'][:100])).fetchone()
        db.execute('UPDATE browser_devices SET last_seen=now() WHERE id=%s', (device['id'],))
    return {'id': row['id'], 'noted_at': row['noted_at'].isoformat()}
