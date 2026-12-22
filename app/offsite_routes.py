"""Settings page for encrypted backup copies outside this computer."""
import html
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from app import offsite
from app.browser_history import admin, csrf, form
from app.db import connect
from app.layout import render_page
from app.timeline import local

router = APIRouter()
STATES = {'untested': 'Not tested', 'pending': 'Testing…', 'passed': 'Passed', 'failed': 'Failed', 'idle': 'Waiting for the next backup',
          'requested': 'Starting…', 'running': 'Sending…', 'succeeded': 'Succeeded'}


def when(moment):
    return local(moment).strftime('%d %b %Y, %H:%M')


def render(request, error='', values=None):
    state = offsite.status()
    config = {**state['config'], **(values or {})}
    esc = lambda value: html.escape(str(value), quote=True)
    checked = lambda value: ' checked' if value else ''
    saved = lambda has: 'Saved. Leave blank to keep it.' if has else 'Not set yet.'
    body = '<section class="panel content-panel"><h2>Where to save copies</h2><p>Your daily backups stay on this computer. Add an address here to also keep encrypted copies somewhere else, so losing this computer does not lose your archive.</p>'
    if error:
        body += f'<p role="alert"><strong>{esc(error)}</strong></p>'
    elif request.query_params.get('saved'):
        body += '<p role="status">Settings saved.</p>'
    body += f'<form method="post" action="/settings/backup" class="offsite-form"><input type="hidden" name="csrf" value="{csrf(request)}"><label for="kind">Type of storage</label><select id="kind" name="kind">'
    for value, label in (('webdav', 'WebDAV folder (Nextcloud, Synology and similar)'), ('s3', 'S3-compatible (Backblaze B2, Cloudflare R2, AWS)')):
        body += f'<option value="{value}"{" selected" if config["kind"] == value else ""}>{label}</option>'
    body += f'''</select><label for="url">Address to save to</label><input id="url" name="url" type="url" value="{esc(config['url'])}" required maxlength="2000" placeholder="https://" autocomplete="off">
<p>WebDAV: the address of a folder that already exists, such as <code>https://cloud.example.com/remote.php/dav/files/me/backups</code>.<br>S3: the endpoint followed by the bucket, such as <code>https://s3.us-west-004.backblazeb2.com/my-bucket</code>.<br>Google Drive, Dropbox and iCloud sharing links do not work here.</p>
<label for="username">Username or access key ID</label><input id="username" name="username" value="{esc(config['username'])}" maxlength="300" autocomplete="off">
<label for="password">Password or secret key</label><input id="password" name="password" type="password" maxlength="1000" autocomplete="new-password"><p>{saved(config['has_password'])} Use an app password or a key limited to this folder or bucket if your provider offers one.</p>
<label for="region">S3 region (optional)</label><input id="region" name="region" value="{esc(config['region'])}" maxlength="60" placeholder="Detected from the address" autocomplete="off">
<h3>Encryption password</h3><p>Copies are encrypted before they leave this computer. <strong>Keep this password somewhere else too, such as a password manager.</strong> Without it, nobody can open the copies, including you.</p>
<label for="passphrase">Encryption password (at least 12 characters)</label><input id="passphrase" name="passphrase" type="password" maxlength="500" autocomplete="new-password"><p>{saved(config['has_passphrase'])} A new password applies to future copies only.</p>
<label for="passphrase_again">Repeat encryption password</label><input id="passphrase_again" name="passphrase_again" type="password" maxlength="500" autocomplete="new-password">
<h3>Copies</h3><label for="keep">Number of copies to keep there</label><input id="keep" name="keep" type="number" min="1" max="60" value="{esc(config['keep'])}" required>
<label><input type="checkbox" name="include_desktop" value="1"{checked(config['include_desktop'])}> Include Obsidian app settings (about half of each copy)</label>
<label><input type="checkbox" name="enabled" value="1"{checked(config['enabled'])}> Send a copy after every daily backup</label>
<div class="offsite-actions"><button name="action" value="save">Save</button><button name="action" value="test">Save and test connection</button><button name="action" value="run">Save and send a copy now</button></div></form></section>'''
    live = state['config']
    body += f'''<section class="panel content-panel"><h2>Status</h2><p><strong>Connection test:</strong> {STATES[live['test_state']]}{'. ' + esc(live['test_message']) if live['test_message'] else ''}</p>
<p><strong>Latest copy:</strong> {STATES[live['run_state']]}{'. ' + esc(live['run_message']) if live['run_message'] else ''}{' Trying again within an hour.' if live['run_state'] == 'failed' and live['enabled'] else ''}</p>'''
    if state['overdue']:
        body += f'<p role="alert"><strong>No copy has been saved for {offsite.OVERDUE_DAYS} days or more.</strong></p>'
    if state['copies']:
        body += '<table><thead><tr><th scope="col">Copy</th><th scope="col">Size</th><th scope="col">Saved</th></tr></thead><tbody>' + ''.join(
            f'<tr><td>{esc(row["name"])}</td><td>{row["bytes"] / 1048576:,.0f} MB</td><td>{when(row["uploaded_at"])}</td></tr>' for row in state['copies']) + '</tbody></table>'
    else:
        body += '<p>No copies have been saved to this address yet.</p>'
    body += '<a class="button" href="/settings/backup">Refresh status</a></section><section class="panel content-panel"><h2>Opening a copy</h2><p>Copies are standard OpenPGP files. On any computer with GnuPG installed, this asks for your encryption password and unpacks the backup into the current folder:</p><p><code>gpg -d forgetfulme-DATE.tar.gpg | tar -xf -</code></p><p>Each copy also contains the app’s settings file with its passwords, so treat the unpacked files as private.</p></section>'
    return HTMLResponse(render_page(body, 'Backup destination', '/settings/backup'), status_code=400 if error else 200)


@router.get('/settings/backup', dependencies=[Depends(admin)])
def show(request: Request):
    return render(request)


@router.post('/settings/backup', dependencies=[Depends(admin)])
async def save(request: Request):
    data = {key: values[0] for key, values in (await form(request)).items()}
    current = offsite.settings()
    action = data.get('action', 'save')
    password, passphrase = data.get('password', ''), data.get('passphrase', '')
    values = dict(kind=data.get('kind', ''), url=data.get('url', '').strip(), username=data.get('username', '').strip(), region=data.get('region', '').strip(),
                  enabled=data.get('enabled') == '1', include_desktop=data.get('include_desktop') == '1', keep=data.get('keep', ''))
    try:
        values['url'] = offsite.validate_url(values['kind'], values['url'])
        if not values['keep'].isdigit() or not 1 <= int(values['keep']) <= 60:
            raise offsite.OffsiteError('Keep between 1 and 60 copies.')
        if any(ord(c) < 32 for c in values['username'] + password + passphrase) or len(values['username']) > 300 or max(len(password), len(passphrase)) > 1000:
            raise offsite.OffsiteError('The username or password has characters that cannot be used, or is too long.')
        if values['kind'] == 'webdav' and ':' in values['username']:
            raise offsite.OffsiteError('A WebDAV username cannot contain ":".')
        if values['region'] and not all(c.isalnum() or c == '-' for c in values['region']):
            raise offsite.OffsiteError('The region can only contain letters, numbers and dashes.')
        if passphrase != data.get('passphrase_again', ''):
            raise offsite.OffsiteError('The two encryption passwords do not match.')
        if passphrase and len(passphrase) < 12:
            raise offsite.OffsiteError('Use at least 12 characters for the encryption password.')
        # A saved password is only ever sent to the address and username it was entered for.
        same = all(values[key] == current[key] for key in ('kind', 'url', 'username'))
        if values['kind'] == 's3' and not (values['username'] and (password or (same and current['has_password']))):
            raise offsite.OffsiteError('S3 storage needs an access key ID and its secret key.')
        if (values['enabled'] or action == 'run') and not (passphrase or current['has_passphrase']):
            raise offsite.OffsiteError('Set an encryption password before sending copies.')
    except offsite.OffsiteError as error:
        return render(request, str(error), values)
    key = offsite.secret_key()
    with connect() as db:
        db.execute("INSERT INTO offsite_settings(id,kind,url) VALUES (1,%s,%s) ON CONFLICT(id) DO NOTHING", (values['kind'], values['url']))
        db.execute("""UPDATE offsite_settings SET kind=%s,url=%s,username=%s,region=%s,enabled=%s,include_desktop=%s,keep=%s,
            password=CASE WHEN %s<>'' THEN pgp_sym_encrypt(%s,%s) WHEN %s THEN password ELSE NULL END,
            passphrase=CASE WHEN %s<>'' THEN pgp_sym_encrypt(%s,%s) ELSE passphrase END,
            test_state=CASE WHEN %s THEN 'pending' WHEN %s AND %s='' THEN test_state ELSE 'untested' END,
            test_message=CASE WHEN NOT %s AND %s AND %s='' THEN test_message END,
            run_state=CASE WHEN run_state='running' THEN run_state WHEN %s THEN 'requested' ELSE 'idle' END,
            run_message=CASE WHEN run_state='running' THEN run_message END,next_attempt=now(),updated_at=now() WHERE id=1""",
                   (values['kind'], values['url'], values['username'], values['region'], values['enabled'], values['include_desktop'], int(values['keep']),
                    password, password, key, same, passphrase, passphrase, key,
                    action == 'test', same, password, action == 'test', same, password, action == 'run'))
    return RedirectResponse('/settings/backup?saved=1', status_code=303)
