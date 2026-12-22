"""Encrypted outside copies: signing, upload, verification, retention, failures, restore and settings."""
import base64
import hashlib
import http.cookiejar
import http.server
import io
import os
import re
import subprocess
import tarfile
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from app import offsite
from app.db import connect, require_isolated_test

require_isolated_test()
# Published AWS Signature Version 4 example (GET Object).
headers = offsite.sign_s3('GET', 'examplebucket.s3.amazonaws.com', '/test.txt', {'range': 'bytes=0-9'}, hashlib.sha256(b'').hexdigest(),
                          'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 'us-east-1', datetime(2013, 5, 24, tzinfo=timezone.utc))
assert headers['Authorization'].endswith('Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41')
for kind, url in (('webdav', 'http://cloud.example.com/x'), ('webdav', 'https://user:pw@cloud.example.com/x'), ('webdav', 'https://cloud.example.com/x?y=1'),
                  ('webdav', 'https://drive.google.com/drive/folders/abc'), ('webdav', 'https://www.dropbox.com/s/abc'), ('s3', 'https://s3.example.com'),
                  ('webdav', 'file:///etc'), ('webdav', 'https://cloud.example.com/a/../b'), ('other', 'https://example.com/x')):
    try:
        offsite.validate_url(kind, url)
        raise AssertionError('Accepted ' + url)
    except offsite.OffsiteError:
        pass
assert offsite.region_for(dict(region='', url='https://s3.us-west-004.backblazeb2.com/b')) == 'us-west-004'
assert offsite.region_for(dict(region='auto', url='https://x.r2.cloudflarestorage.com/b')) == 'auto'

files, seen, mode = {}, [], {'value': 'ok'}


class Storage(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body=b''):
        self.send_response(code)
        if code == 302:
            self.send_header('Location', '/elsewhere')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        seen.append((self.command, self.path, dict(self.headers)))
        expected = 'Basic ' + base64.b64encode(b'me:storage secret').decode()
        auth = self.headers.get('Authorization', '')
        if mode['value'] in ('302', '404', '507'):
            return self.reply(int(mode['value']))
        if auth != expected and not auth.startswith('AWS4-HMAC-SHA256 Credential=key/'):
            return self.reply(401)
        if self.command == 'PUT':
            if auth.startswith('AWS4') and self.headers['x-amz-content-sha256'] != hashlib.sha256(body).hexdigest():
                return self.reply(400)
            files[self.path] = body[:-1] if mode['value'] == 'corrupt' else body
            return self.reply(201)
        if self.path not in files:
            return self.reply(404)
        if self.command == 'DELETE':
            del files[self.path]
            return self.reply(204)
        self.reply(200, files[self.path])
    do_GET = do_PUT = do_DELETE = handle_any

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Storage)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/dav/my backups'.replace(' ', '%20')

base = os.environ['FM_TEST_BASE_URL']
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def page(path, data=None):
    try:
        with client.open(base + path, urllib.parse.urlencode(data).encode() if data else None, timeout=15) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


login = re.search(r'name="csrf" value="([a-f0-9]+)"', page('/login')[1])[1]
page('/login', {'csrf': login, 'username': os.environ['ADMIN_USER'], 'password': os.environ['ADMIN_PASSWORD']})
secret, passphrase = 'storage secret', 'correct horse battery ✓'
good = dict(csrf=re.search(r'name="csrf" value="([a-f0-9]+)"', page('/settings/backup')[1])[1], kind='webdav', url=url, username='me', password=secret,
            passphrase=passphrase, passphrase_again=passphrase, keep='2', enabled='1', include_desktop='1', action='test', region='')


def save(expect=200, **changes):
    code, body = page('/settings/backup', {k: v for k, v in {**good, **changes}.items() if v is not None})
    assert code == expect, (code, re.findall(r'role="alert">(.*?)</p>', body))
    assert secret not in body and passphrase not in body, 'Secrets must never be shown'
    return body


def make_backup(name):
    folder = backups / name
    folder.mkdir()
    for part in ('database.dump', 'vault.tar.gz', 'content.tar.gz', 'obsidian-config.tar.gz'):
        (folder / part).write_bytes(part.encode() + os.urandom(200_000))
    return folder


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    backups = root / 'backups'
    offsite.BACKUPS, offsite.WORK, offsite.ENV_FILE = backups, root / 'work', root / '.env'
    backups.mkdir()
    offsite.WORK.mkdir()
    offsite.ENV_FILE.write_text('ADMIN_PASSWORD=synthetic\n')
    (backups / 'manual-folder').mkdir()
    try:
        # Settings validation, with no destination saved by any rejected form.
        assert save(403, csrf='bad')
        for wrong in (dict(url='https://drive.google.com/x'), dict(passphrase='short', passphrase_again='short'), dict(passphrase_again='different password'),
                      dict(keep='0'), dict(keep='x'), dict(username='a:b'), dict(kind='s3', username=''), dict(passphrase='', passphrase_again=''), dict(region='a b')):
            save(400, **wrong)
        assert not offsite.settings()['url']
        assert 'cannot be saved to it' in save(400, url='https://drive.google.com/x')
        save()
        with connect() as db:
            raw = db.execute('SELECT password,passphrase FROM offsite_settings').fetchone()
        assert secret.encode() not in bytes(raw['password']) and passphrase.encode() not in bytes(raw['passphrase'])

        # Connection test leaves nothing behind; no backup exists yet.
        offsite.cycle()
        assert offsite.settings()['test_state'] == 'passed' and not files

        # Automatic copy, exact restore, then nothing further until a newer backup exists.
        first = make_backup('20261201T010101Z')
        offsite.cycle()
        state = offsite.settings()
        assert state['run_state'] == 'succeeded', state['run_message']
        name = '/dav/my%20backups/forgetfulme-20261201T010101Z.tar.gpg'
        assert list(files) == [name] and not list(offsite.WORK.iterdir())
        assert b'synthetic' not in files[name] and (first / 'database.dump').read_bytes()[:500] not in files[name]
        uploads = len(seen)
        offsite.cycle()
        assert len(seen) == uploads

        def decrypt(data, password):
            home = root / 'gpg'
            home.mkdir(mode=0o700, exist_ok=True)
            (root / 'copy.gpg').write_bytes(data)
            return subprocess.run(['gpg', '--batch', '--quiet', '--no-symkey-cache', '--homedir', str(home), '--pinentry-mode', 'loopback', '--passphrase-fd', '0', '-d', str(root / 'copy.gpg')],
                                  input=password.encode() + b'\n', capture_output=True)
        result = decrypt(files[name], passphrase)
        assert result.returncode == 0
        with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
            unpacked = {m.name: archive.extractfile(m).read() for m in archive}
        assert unpacked.pop('settings.env') == b'ADMIN_PASSWORD=synthetic\n' and b'pg_restore' in unpacked.pop('README.txt')
        assert unpacked == {p.name: p.read_bytes() for p in first.iterdir()}
        assert decrypt(files[name], 'wrong password here').returncode
        damaged = bytearray(files[name])
        damaged[len(damaged) // 2] ^= 1
        assert decrypt(bytes(damaged), passphrase).returncode, 'Damage must be detected'

        # Keep the newest two; never touch files this app did not send.
        files['/dav/my%20backups/family-photo.jpg'] = b'personal'
        for backup in ('20261202T010101Z', '20261203T010101Z'):
            make_backup(backup)
            offsite.cycle()
        assert sorted(files) == ['/dav/my%20backups/family-photo.jpg'] + [f'/dav/my%20backups/forgetfulme-2026120{n}T010101Z.tar.gpg' for n in (2, 3)]
        assert len(offsite.status()['copies']) == 2 and not offsite.status()['attention']

        # Failures are explained, retried later, and never recorded or used to remove good copies.
        make_backup('20261204T010101Z')
        for value, words in (('corrupt', 'does not match'), ('302', 'different address'), ('404', 'not found'), ('507', 'full')):
            mode['value'] = value
            with connect() as db:
                db.execute('UPDATE offsite_settings SET next_attempt=now()')
            offsite.cycle()
            state = offsite.status()
            assert state['attention'] and words in state['config']['run_message'], state['config']['run_message']
            assert len(state['copies']) == 2 and state['config']['next_attempt'] > datetime.now(timezone.utc)
            assert not any(path == '/elsewhere' for _, path, _ in seen)
            attempts = len(seen)
            offsite.cycle()
            assert len(seen) == attempts, 'Must wait before retrying'
        assert 'Needs attention' in page('/')[1] and not list(offsite.WORK.iterdir())
        mode['value'] = 'ok'
        save(password='', passphrase='', passphrase_again='', action='run', include_desktop=None)
        offsite.cycle()
        assert offsite.settings()['run_state'] == 'succeeded'
        newest = decrypt(files['/dav/my%20backups/forgetfulme-20261204T010101Z.tar.gpg'], passphrase)
        with tarfile.open(fileobj=io.BytesIO(newest.stdout)) as archive:
            assert 'obsidian-config.tar.gz' not in archive.getnames() and 'database.dump' in archive.getnames()

        # A changed address must not receive the old password; copies at the old address stay.
        before = dict(files)
        save(url=url.replace('/dav/', '/other/'), password='', passphrase='', passphrase_again='')
        assert not offsite.settings()['has_password'] and offsite.settings()['has_passphrase'] and not offsite.status()['copies']
        offsite.cycle()
        assert 'refused' in offsite.settings()['test_message'] and files == before
        assert all('Authorization' not in headers or headers['Authorization'] == 'Basic ' + base64.b64encode(b'me:').decode()
                   for _, path, headers in seen if path.startswith('/other/'))

        # S3 addresses use signed requests, never the plain password.
        save(kind='s3', url=url.replace('/dav/my%20backups', '/bucket/folder'), username='key', password=secret)
        offsite.cycle()
        assert offsite.settings()['run_state'] == 'succeeded' and '/bucket/folder/forgetfulme-20261204T010101Z.tar.gpg' in files
        assert all(secret not in str(headers) for _, path, headers in seen if path.startswith('/bucket/'))

        with connect() as db:
            db.execute("UPDATE offsite_copies SET uploaded_at=now()-interval '4 days'")
        assert offsite.status()['overdue'] and '3 days or more' in page('/settings/backup')[1]
        print('Outside copies: signing, address rules, encrypted secrets, restore, damage detection, retention, failure handling and settings passed')
    finally:
        server.shutdown()
        with connect() as db:
            db.execute('DELETE FROM offsite_settings')
            db.execute('DELETE FROM offsite_copies')
