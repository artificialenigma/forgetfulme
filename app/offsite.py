"""Encrypted copies of scheduled backups, sent to a destination chosen in settings.

Each copy is one standard OpenPGP file: `gpg -d FILE | tar -xf -` opens it without this app.
"""
import base64
import hashlib
import hmac
import http.client
import io
import logging
import os
import re
import shutil
import socket
import ssl
import subprocess
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
from app.db import connect

OFFSITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS offsite_settings (
 id integer PRIMARY KEY CHECK(id=1), kind text NOT NULL CHECK(kind IN ('webdav','s3')),
 url text NOT NULL, username text NOT NULL DEFAULT '', region text NOT NULL DEFAULT '',
 password bytea, passphrase bytea, enabled boolean NOT NULL DEFAULT false,
 keep integer NOT NULL DEFAULT 3 CHECK(keep BETWEEN 1 AND 60), include_desktop boolean NOT NULL DEFAULT true,
 test_state text NOT NULL DEFAULT 'untested', test_message text,
 run_state text NOT NULL DEFAULT 'idle', run_message text, next_attempt timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS offsite_copies (
 destination text NOT NULL, name text NOT NULL, bytes bigint NOT NULL, sha256 text NOT NULL,
 uploaded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(destination,name)
);
"""
BACKUPS = Path('/backups')
WORK = Path('/work')
ENV_FILE = Path('/run/forgetfulme/settings.env')
BACKUP_NAME = re.compile(r'\d{8}T\d{6}Z')
CHUNK = 1024 * 1024
OVERDUE_DAYS = 3
# Web pages for viewing files, not addresses a program can save to.
SHARE_HOSTS = ('drive.google.com', 'docs.google.com', 'dropbox.com', 'icloud.com', 'onedrive.live.com', '1drv.ms', 'sharepoint.com')


class OffsiteError(Exception):
    """A problem described in words that are safe to show in settings."""


def secret_key():
    return hashlib.sha256(('forgetfulme:offsite:' + os.environ['ADMIN_PASSWORD']).encode()).hexdigest()


def settings(secrets=False):
    fields = 'kind,url,username,region,enabled,keep,include_desktop,test_state,test_message,run_state,run_message,next_attempt,updated_at'
    with connect() as db:
        if secrets:
            return db.execute(f'SELECT {fields},pgp_sym_decrypt(password,%s) AS password,pgp_sym_decrypt(passphrase,%s) AS passphrase FROM offsite_settings WHERE id=1', (secret_key(),) * 2).fetchone()
        row = db.execute(f'SELECT {fields},password IS NOT NULL AS has_password,passphrase IS NOT NULL AS has_passphrase FROM offsite_settings WHERE id=1').fetchone()
    return row or dict(kind='webdav', url='', username='', region='', enabled=False, keep=3, include_desktop=True, test_state='untested',
                       test_message=None, run_state='idle', run_message=None, has_password=False, has_passphrase=False)


def validate_url(kind, value):
    value = value.strip().rstrip('/')
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or '').lower()
        parsed.port
    except ValueError:
        raise OffsiteError('That address is not valid. Copy it again from your storage provider.')
    if kind not in ('webdav', 's3'):
        raise OffsiteError('Choose a type of storage.')
    if any(host == name or host.endswith('.' + name) for name in SHARE_HOSTS):
        raise OffsiteError('That is a link for viewing files in a browser, so backups cannot be saved to it. Use a WebDAV folder address or S3-compatible storage.')
    fixture = os.environ.get('FM_TEST_ISOLATED') and host == '127.0.0.1'
    if parsed.scheme != 'https' and not fixture:
        raise OffsiteError('The address must start with https:// so your password is protected.')
    if not host or parsed.username or parsed.password or parsed.query or parsed.fragment or len(value) > 2000 or re.search(r'[\s\\]|/\.\.?(/|$)', value):
        raise OffsiteError('Use a plain folder address without a password, "?" or "#" in it. Enter the username and password separately.')
    if kind == 's3' and not parsed.path.strip('/'):
        raise OffsiteError('Add the bucket name to the end of the address, for example https://s3.us-west-004.backblazeb2.com/my-bucket')
    return value


def destination_id(config):
    return hashlib.sha256((config['kind'] + '\0' + config['url']).encode()).hexdigest()


def region_for(config):
    if config['region']:
        return config['region']
    match = re.match(r's3[.-]([a-z]{2}-[a-z0-9-]+)\.', urlsplit(config['url']).hostname or '')
    return match[1] if match else 'us-east-1'


def sign_s3(method, host, path, headers, payload_hash, access, secret, region, moment):
    """AWS Signature Version 4 for a request without a query string."""
    stamp = moment.strftime('%Y%m%dT%H%M%SZ')
    signed = {'host': host, 'x-amz-content-sha256': payload_hash, 'x-amz-date': stamp, **{k.lower(): v for k, v in headers.items()}}
    names = ';'.join(sorted(signed))
    canonical = '\n'.join([method, path, '', *(f'{name}:{signed[name].strip()}' for name in sorted(signed)), '', names, payload_hash])
    scope = f'{stamp[:8]}/{region}/s3/aws4_request'
    key = ('AWS4' + secret).encode()
    for part in (stamp[:8], region, 's3', 'aws4_request'):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    text = '\n'.join(['AWS4-HMAC-SHA256', stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    signature = hmac.new(key, text.encode(), hashlib.sha256).hexdigest()
    return {'x-amz-content-sha256': payload_hash, 'x-amz-date': stamp, **headers,
            'Authorization': f'AWS4-HMAC-SHA256 Credential={access}/{scope},SignedHeaders={names},Signature={signature}'}


def explain(status, config):
    if 300 <= status < 400:
        return 'The storage sent us to a different address. Enter the final folder address instead.'
    if status in (401, 403):
        return 'The storage refused the username or password, or this account may not write there.'
    if status in (404, 409):
        return 'The bucket was not found. Check its name in the address.' if config['kind'] == 's3' else 'The folder was not found. Create it first, then check the address.'
    if status == 405:
        return 'This address does not accept files. Check that it is a WebDAV folder address.'
    if status in (413, 507):
        return 'The storage is full or does not accept files this large.'
    return f'The storage returned an error (code {status}).'


def request(config, method, name, body=None, size=0, digest=None, sink=None):
    """One request, never following redirects, so credentials only reach the chosen server."""
    parsed = urlsplit(config['url'])
    host = parsed.hostname + ('' if parsed.port in (None, 443) else f':{parsed.port}')
    path = quote(parsed.path, safe='/%~-._') + '/' + quote(name)
    payload_hash = digest or hashlib.sha256(b'').hexdigest()
    headers = {}
    if config['kind'] == 's3':
        headers = sign_s3(method, host, path, {}, payload_hash, config['username'], config['password'] or '', region_for(config), datetime.now(timezone.utc))
    elif config['username'] or config['password']:
        headers['Authorization'] = 'Basic ' + base64.b64encode(f"{config['username']}:{config['password'] or ''}".encode()).decode()
    if method == 'PUT':
        headers |= {'Content-Length': str(size), 'Content-Type': 'application/octet-stream'}
    secure = parsed.scheme == 'https'
    connection = (http.client.HTTPSConnection if secure else http.client.HTTPConnection)(parsed.hostname, parsed.port, timeout=120)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            if method == 'DELETE' and response.status == 404:
                return
            raise OffsiteError(explain(response.status, config))
        while chunk := response.read(CHUNK):
            if sink:
                sink(chunk)
    except ssl.SSLError:
        raise OffsiteError('The secure connection failed. The storage may use a certificate this app does not trust.')
    except socket.gaierror:
        raise OffsiteError('The server name was not found. Check the address and your internet connection.')
    except (OSError, http.client.HTTPException):
        raise OffsiteError('The connection failed or was interrupted. It may be offline, full, or refusing large files.')
    finally:
        connection.close()


class Progress(io.RawIOBase):
    """File body that keeps the service heartbeat fresh during long uploads."""
    def __init__(self, stream, beat):
        self.stream, self.beat = stream, beat

    def readable(self):
        return True

    def read(self, size=-1):
        self.beat()
        return self.stream.read(CHUNK if size is None or size < 0 else size)


def store(config, name, path, digest, beat=lambda: None):
    """Upload a file, then read it back and compare every byte's hash."""
    with open(path, 'rb') as stream:
        request(config, 'PUT', name, Progress(stream, beat), os.path.getsize(path), digest)
    check = hashlib.sha256()

    def sink(chunk):
        check.update(chunk)
        beat()
    request(config, 'GET', name, sink=sink)
    if check.hexdigest() != digest:
        raise OffsiteError('The uploaded copy does not match the original, so it was not accepted.')


def hash_file(path, beat=lambda: None):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        while chunk := stream.read(CHUNK):
            digest.update(chunk)
            beat()
    return digest.hexdigest()


RESTORE = '''Forgetful Me backup

database.dump           PostgreSQL backup (pg_restore)
vault.tar.gz            Obsidian vault
content.tar.gz          captured content
obsidian-config.tar.gz  Obsidian app settings, when included
settings.env            the app's .env file, needed to use saved passwords

Open "Backups and restore" in the project README for the restore steps.
'''


def bundle(folder, output, passphrase, include_desktop=True, env_file=None, beat=lambda: None):
    """Encrypt a backup folder into one OpenPGP file without writing plaintext anywhere."""
    env_file = ENV_FILE if env_file is None else env_file
    files = [folder / name for name in ('database.dump', 'vault.tar.gz', 'content.tar.gz')]
    if include_desktop:
        files.append(folder / 'obsidian-config.tar.gz')
    if not all(path.is_file() and not path.is_symlink() for path in [*files, env_file]):
        raise OffsiteError('The newest backup or the settings file is incomplete, so nothing was sent.')
    home = Path('/tmp/offsite-gpg')
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(mode=0o700)
    reader, writer = os.pipe()
    try:
        process = subprocess.Popen(['gpg', '--batch', '--yes', '--quiet', '--no-symkey-cache', '--pinentry-mode', 'loopback', '--passphrase-fd', str(reader),
                                    '--symmetric', '--cipher-algo', 'AES256', '--s2k-digest-algo', 'SHA512', '--s2k-count', '65011712', '--compress-algo', 'none',
                                    '--output', str(output)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   pass_fds=(reader,), env={'PATH': os.environ['PATH'], 'GNUPGHOME': str(home)})
        os.write(writer, passphrase.encode() + b'\n')
        os.close(writer)
        writer = None
        with process.stdin as target, tarfile.open(fileobj=target, mode='w|') as archive:
            readme = tarfile.TarInfo('README.txt')
            readme.size = len(RESTORE.encode())
            archive.addfile(readme, io.BytesIO(RESTORE.encode()))
            for path, name in [*((path, path.name) for path in files), (env_file, 'settings.env')]:
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = path.stat().st_size, 0o600, int(path.stat().st_mtime)
                with open(path, 'rb') as stream:
                    archive.addfile(info, stream)
                beat()
        if process.wait(timeout=600):
            raise OffsiteError('The backup could not be encrypted.')
    except BrokenPipeError:
        raise OffsiteError('The backup could not be encrypted. Free disk space may be low.')
    finally:
        os.close(reader)
        if writer is not None:
            os.close(writer)
        shutil.rmtree(home, ignore_errors=True)


def newest_backup(backups=None):
    backups = BACKUPS if backups is None else backups
    names = sorted(p.name for p in backups.iterdir() if BACKUP_NAME.fullmatch(p.name) and p.is_dir() and not p.is_symlink())
    return backups / names[-1] if names else None


def update(**values):
    with connect() as db:
        db.execute('UPDATE offsite_settings SET ' + ','.join(f'{name}=%s' for name in values) + ' WHERE id=1', tuple(values.values()))


def test_connection(config):
    payload = b'Forgetful Me connection test. This file can be deleted.\n'
    name = 'forgetfulme-connection-test.txt'
    path = WORK / name
    path.write_bytes(payload)
    try:
        store(config, name, path, hashlib.sha256(payload).hexdigest())
        request(config, 'DELETE', name)
    finally:
        path.unlink(missing_ok=True)


def send(config, folder, beat=lambda: None):
    if not config['passphrase']:
        raise OffsiteError('Set an encryption password first.')
    name = f'forgetfulme-{folder.name}.tar.gpg'
    path = WORK / name
    try:
        if shutil.disk_usage(WORK).free < 2 * sum(p.stat().st_size for p in folder.iterdir()):
            raise OffsiteError('There is not enough free disk space to prepare the copy.')
        bundle(folder, path, config['passphrase'], config['include_desktop'], beat=beat)
        digest, size = hash_file(path, beat), path.stat().st_size
        store(config, name, path, digest, beat)
    finally:
        path.unlink(missing_ok=True)
    destination = destination_id(config)
    with connect() as db:
        db.execute("""INSERT INTO offsite_copies(destination,name,bytes,sha256) VALUES (%s,%s,%s,%s)
            ON CONFLICT(destination,name) DO UPDATE SET bytes=excluded.bytes,sha256=excluded.sha256,uploaded_at=now()""", (destination, name, size, digest))
        # Only copies this app recorded sending are ever removed from the destination.
        old = db.execute('SELECT name FROM offsite_copies WHERE destination=%s ORDER BY name DESC OFFSET %s', (destination, config['keep'])).fetchall()
    for row in old:
        try:
            request(config, 'DELETE', row['name'])
        except OffsiteError:
            return size, ' An older copy could not be removed there; it will be tried again next time.'
        with connect() as db:
            db.execute('DELETE FROM offsite_copies WHERE destination=%s AND name=%s', (destination, row['name']))
    return size, ''


def status():
    """Plain summary for the overview and settings pages."""
    config = settings()
    with connect() as db:
        copies = db.execute('SELECT name,bytes,uploaded_at FROM offsite_copies WHERE destination=%s ORDER BY name DESC', (destination_id(config),)).fetchall()
    last = max((row['uploaded_at'] for row in copies), default=None)
    since = last or config.get('updated_at')
    overdue = bool(config['enabled'] and since and (datetime.now(timezone.utc) - since).days >= OVERDUE_DAYS)
    return dict(config=config, copies=copies, last=last, overdue=overdue, attention=bool(config['enabled'] and (overdue or config['run_state'] == 'failed')))


_last_beat = 0


def heartbeat():
    global _last_beat
    if time.monotonic() - _last_beat < 10 and _last_beat:
        return
    _last_beat = time.monotonic()
    with connect() as db:
        db.execute("INSERT INTO service_status(service) VALUES ('offsite') ON CONFLICT(service) DO UPDATE SET last_seen=now()")


def cycle():
    public = settings()
    if not public['url']:
        return
    folder = newest_backup()
    due = False
    if public['run_state'] == 'requested':
        due = True
    elif public['enabled'] and folder and public['next_attempt'] <= datetime.now(timezone.utc):
        with connect() as db:
            due = not db.execute('SELECT 1 FROM offsite_copies WHERE destination=%s AND name=%s', (destination_id(public), f'forgetfulme-{folder.name}.tar.gpg')).fetchone()
    testing = public['test_state'] == 'pending'
    if not (due or testing):
        return
    try:
        config = settings(secrets=True)
    except Exception:
        message = 'Saved passwords cannot be read because the app password changed. Enter them again.'
        if testing:
            update(test_state='failed', test_message=message)
        if due:
            retry_later(message)
        return
    if testing:
        try:
            test_connection(config)
            update(test_state='passed', test_message='A small test file was saved, read back and removed.')
        except Exception as error:
            update(test_state='failed', test_message=describe(error))
    if due:
        if not folder:
            return retry_later('No backup exists yet. The first one is made shortly after the app starts.')
        update(run_state='running', run_message='Encrypting and sending the newest backup.')
        try:
            size, note = send(config, folder, heartbeat)
            update(run_state='succeeded', run_message=f'Copy saved and checked ({size / 1048576:,.0f} MB).' + note)
            logging.info('Outside backup copy saved')
        except Exception as error:
            retry_later(describe(error))


def describe(error):
    return str(error) if isinstance(error, OffsiteError) else 'Something unexpected went wrong. Nothing was removed.'


def retry_later(message):
    with connect() as db:
        db.execute("UPDATE offsite_settings SET run_state='failed',run_message=%s,next_attempt=now()+interval '1 hour' WHERE id=1", (message,))


def main():
    for leftover in WORK.glob('forgetfulme-*'):
        leftover.unlink()
    if settings()['run_state'] == 'running':
        update(run_state='requested' if not settings()['enabled'] else 'idle', run_message=None)
    while True:
        try:
            heartbeat()
            cycle()
        except Exception:
            # Never log addresses, credentials or provider responses.
            logging.error('Outside backup cycle failed; retrying')
        time.sleep(5)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    main()
