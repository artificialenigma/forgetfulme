"""Render a compact operations dashboard using live database data."""
import html
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from zoneinfo import ZoneInfo
from app.layout import render_page

LOCAL = ZoneInfo('Indian/Maldives')


def timestamp(value):
    return value.astimezone(LOCAL).strftime('%d %b, %H:%M:%S')


def badge(text, tone='good'):
    return f'<span class="badge {tone}"><span class="dot" aria-hidden="true"></span>{html.escape(text)}</span>'


def render(state):
    now = datetime.now(timezone.utc)
    services = {item['service']: item for item in state['services']}
    roles = [
        ('worker', 'Worker', 'Captures pages and exports vault notes'),
        ('wiki-worker', 'Wiki worker', 'Publishes source records and runs the AI queue'),
        ('library-worker', 'Library worker', 'Indexes notes and extracts selected PDFs'),
        ('scheduler', 'Scheduler', 'Schedules maintenance every minute'),
    ]
    healthy = sum(bool(services.get(name, {}).get('healthy')) for name, _, _ in roles)
    service_rows = []
    for name, description in [('Webapp', 'Dashboard and API'), ('Database', 'Persistent archive storage')]:
        service_rows.append(f'<tr><th scope="row"><strong>{name}</strong><small>{description}</small></th><td>{badge("Connected")}</td><td><span class="muted">Checked on this page load</span></td></tr>')
    for key, name, description in roles:
        item = services.get(key)
        current = bool(item and item['healthy'])
        seen = timestamp(item['last_seen']) if item else 'No heartbeat received'
        age = max(0, int((now - item['last_seen']).total_seconds())) if item else None
        service_rows.append(f'<tr><th scope="row"><strong>{name}</strong><small>{description}</small></th><td>{badge("Healthy" if current else "Needs attention", "good" if current else "warn")}</td><td><span>{seen}</span><small>{str(age) + " seconds ago" if age is not None else "Waiting for service"}</small></td></tr>')
    crawler=services.get('crawler')
    crawler_state=(crawler.get('details') or {}).get('state','unavailable') if crawler else 'unavailable'
    if crawler and not crawler.get('healthy'):crawler_state='stale'
    crawler_labels={'available':'Available','not_configured':'Not configured','authentication_failed':'Authentication failed','unavailable':'Unavailable','stale':'Check is stale'}
    crawler_ok=crawler_state in ('available','not_configured')
    service_rows.append('<tr><th scope="row"><strong>Page extraction</strong><small>Crawl4AI dependency</small></th><td>'+badge(crawler_labels.get(crawler_state,'Unavailable'),'good' if crawler_ok else 'warn')+'</td><td>'+('Last checked '+timestamp(crawler['last_seen']) if crawler else 'Waiting for capture worker check')+'</td></tr>')
    from app.offsite import status as offsite_status
    copies=offsite_status()
    offsite_ok=not copies['attention']
    offsite_label='Needs attention' if not offsite_ok else 'On' if copies['config']['enabled'] else 'Not set up'
    service_rows.append('<tr><th scope="row"><strong>Outside backup</strong><small>Encrypted copies away from this computer</small></th><td>'+badge(offsite_label,'warn' if not offsite_ok else 'good' if copies['config']['enabled'] else 'neutral')+'</td><td>'+('Last copy '+timestamp(copies['last']) if copies['last'] else 'No copy yet')+' · <a href="/settings/backup">Settings</a></td></tr>')
    recent_rows = []
    for job in state['recent_jobs']:
        complete = job['completed_at'] is not None
        recent_rows.append(f'<tr><td class="job-id">#{job["id"]}</td><th scope="row">Maintenance</th><td>{timestamp(job["created_at"])}</td><td>{badge("Completed" if complete else "Queued", "neutral" if complete else "warn")}</td></tr>')
    if not recent_rows:
        recent_rows.append('<tr><td colspan="4" class="empty">No jobs yet. The scheduler will add the first maintenance job shortly.</td></tr>')
    all_healthy = healthy == len(roles) and crawler_ok and offsite_ok
    body = Template((Path(__file__).parent / 'dashboard.html').read_text()).substitute(
        updated=timestamp(now), overview=badge('Core services connected' if all_healthy else 'Check capture/background services', 'good' if all_healthy else 'warn'),
        healthy=str(healthy + 2), service_count=str(len(roles) + 2), pending=f'{state["jobs"]["pending"]:,}', completed=f'{state["jobs"]["completed"]:,}',
        service_rows=''.join(service_rows), job_rows=''.join(recent_rows),
    )

    knowledge=state.get('library',{})
    body='<section class="panel content-panel"><h2>Your knowledge</h2><p>'+str(knowledge.get('searchable',0))+' searchable files · '+str(knowledge.get('imported',0))+' imported notes · '+str(knowledge.get('generated',0))+' generated navigation/history files · '+str(knowledge.get('reviewed',0))+' reviewed · '+str(knowledge.get('questions',0))+' research questions · '+str(knowledge.get('issues',0))+' health findings</p><p><a href="/library">Search library</a> · <a href="/library/questions">Research questions</a> · <a href="/library/health">Review vault health</a></p></section>'+body
    return render_page(body, "Overview", "/", show_heading=False)
