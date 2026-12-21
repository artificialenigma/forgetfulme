"""Responsive browsing-history presentation with search and bounded link text."""
import html
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo
from app.layout import render_page

LOCAL = ZoneInfo('Indian/Maldives')


def render_history(rows, total, current, pages, pending=0, query=None, notes=(), total_stored=None):
    query = query or {}
    total_stored = total if total_stored is None else total_stored
    searching = bool(query)
    entries = []
    for row in rows:
        url = row['url']
        host = urlsplit(url).hostname or 'Website'
        title = row['title'] or host
        escaped_url = html.escape(url, quote=True)
        local_time = row['visited_at'].astimezone(LOCAL)
        day = local_time.date().isoformat()
        entries.append(f'''<tr><td class="page-cell"><a class="page-title" href="{escaped_url}" title="{html.escape(title, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(title)}</a><span class="page-url" title="{escaped_url}">{html.escape(url)}</span></td><td class="source-cell">{html.escape(row['name'])}</td><td class="time-cell"><time datetime="{row['visited_at'].isoformat()}"><a href="/day?date={day}" title="Open this day">{local_time.strftime('%d %b %Y')}</a><span>{local_time.strftime('%H:%M:%S')}</span></time></td></tr>''')

    def link(page_number):
        return '/history?' + urlencode({**query, 'page': page_number})

    first = (current-1)*50+1 if total else 0
    last = min(current*50, total)
    previous = f'<a class="button" href="{html.escape(link(current-1))}" rel="prev">← Previous</a>' if current > 1 else '<span class="button disabled">← Previous</span>'
    following = f'<a class="button" href="{html.escape(link(current+1))}" rel="next">Next →</a>' if current < pages else '<span class="button disabled">Next →</span>'
    if rows:
        content = '<div class="table-wrap"><table><caption class="sr-only">Browsing visits, most recent first</caption><thead><tr><th scope="col">Page</th><th scope="col">Source</th><th scope="col">Visited · UTC+05:00</th></tr></thead><tbody>' + ''.join(entries) + '</tbody></table></div>'
    elif searching:
        content = '<div class="empty"><h2>No visits match</h2><p>Try fewer words, part of a website name, or a wider date range.</p><a class="button" href="/history">Clear search</a></div>'
    else:
        content = '<div class="empty"><h2>Your browsing history starts here</h2><p>Import a backup or connect a browser to save your visits.</p><a class="button primary" href="/history/import">Import history</a></div>'
    note_items = ''.join(f'''<li><a href="/day?date={note['noted_at'].astimezone(LOCAL).date().isoformat()}">{note['noted_at'].astimezone(LOCAL).strftime('%d %b %Y · %H:%M')}</a><p>{html.escape(note['body'][:400])}{'…' if len(note['body']) > 400 else ''}</p></li>''' for note in notes)
    notes_panel = f'<section class="panel history-notes" aria-label="Matching notes"><div class="panel-top"><span>Your notes matching this search</span><span>{len(notes)} shown</span></div><ol>{note_items}</ol></section>' if note_items else ''
    q = html.escape(query.get('q', ''), quote=True)
    search = f'''<form class="history-search panel" method="get" action="/history" role="search"><label class="grow">Search titles and addresses<input type="search" name="q" value="{q}" placeholder="e.g. invoice github.com" maxlength="500"></label><label>From<input type="date" name="from" value="{html.escape(query.get('from', ''))}"></label><label>To<input type="date" name="to" value="{html.escape(query.get('to', ''))}"></label><button type="submit">Search</button>{'<a class="button" href="/history">Clear</a>' if searching else ''}</form>'''
    subtitle = f'{total:,} matching visit{"" if total == 1 else "s"} of {total_stored:,}' if searching else f'{total:,} stored visits · most recent first'
    body = f'''<div class="heading"><div><p class="eyebrow">YOUR PERSONAL ARCHIVE</p><h1>Browsing history</h1><p class="subtitle">{subtitle}</p></div><div class="day-nav"><a class="button" href="/day">Today’s timeline</a><a class="button primary" href="/history/import">Import history</a></div></div>{search}<p class="footnote">Obsidian visit indexes: {total_stored-pending:,} exported · {pending:,} pending. <a href="/history/capture">Page scraping status →</a> <a href="/vault">Open vault →</a> Refresh to update.</p>{notes_panel}<section class="history-panel panel" aria-label="History entries"><div class="panel-top"><span>Showing {first:,}–{last:,} of {total:,}</span><span>Times in Maldives · UTC+05:00</span></div>{content}<div class="pagination">{previous}<span>Page {current:,} of {pages:,}</span>{following}</div></section><p class="footnote">Every search word must appear in the title or address. Click a date to see that whole day.</p>'''
    return render_page(body, 'Browsing history', '/history', show_heading=False)
