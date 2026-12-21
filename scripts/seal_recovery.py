#!/usr/bin/env python3
"""Prepare and validate an authenticated encrypted local recovery bundle.

No off-host transfer. Keep the generated key separate from the eventual bundle
copy; owner-only files on the same computer are not disaster-recovery storage.
"""
import argparse,hashlib,json,os,secrets,tarfile,tempfile
from pathlib import Path
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--backup-dir',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args();folder=a.backup_dir.resolve()
if not folder.is_relative_to((ROOT/'backups').resolve()) or not folder.name.startswith('recovery-') or not a.report.resolve().is_relative_to((ROOT/'reports').resolve()):p.error('Repository recovery snapshot and report required')
saved=json.loads((folder/'manifest-private.json').read_text());expected={**saved['files'],'manifest-private.json':hashlib.sha256((folder/'manifest-private.json').read_bytes()).hexdigest()}
if sum((folder/n).stat().st_size for n in expected)>2*1024**3:raise RuntimeError('Snapshot exceeds sealed bundle budget')
for name,digest in expected.items():
 path=folder/name
 if Path(name).name!=name or path.is_symlink() or path.stat().st_mode&0o077 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise RuntimeError('Private manifest, permissions or file mismatch')
key=secrets.token_bytes(32);nonce=secrets.token_bytes(12);header=b'FMR1'+nonce
keydir=ROOT/'backups'/'recovery-keys';keydir.mkdir(mode=0o700,exist_ok=True);keydir.chmod(0o700)
keyfile=keydir/(folder.name+'.key');bundle=ROOT/'backups'/(folder.name+'.aesgcm')
# Exclusive creation refuses overwriting either recovery material.
with keyfile.open('xb') as f:os.chmod(keyfile,0o600);f.write(key)
try:
 with bundle.open('xb') as output:
  os.chmod(bundle,0o600);output.write(header);encryptor=Cipher(algorithms.AES(key),modes.GCM(nonce)).encryptor();encryptor.authenticate_additional_data(header)
  class Sink:
   def write(self,data):output.write(encryptor.update(data));return len(data)
   def flush(self):output.flush()
  with tarfile.open(fileobj=Sink(),mode='w|') as archive:
   for name in sorted(expected):archive.add(folder/name,arcname=name,recursive=False)
  output.write(encryptor.finalize());output.write(encryptor.tag)
 def decrypt(secret,target):
  size=bundle.stat().st_size
  with bundle.open('rb') as source:
   hdr=source.read(16);source.seek(-16,2);tag=source.read(16);source.seek(16)
   dec=Cipher(algorithms.AES(secret),modes.GCM(hdr[4:],tag)).decryptor();dec.authenticate_additional_data(hdr);remaining=size-32
   while remaining:
    data=source.read(min(1024**2,remaining));remaining-=len(data);target.write(dec.update(data))
   target.write(dec.finalize())
 with tempfile.TemporaryFile(dir=ROOT/'backups') as plain:
  decrypt(keyfile.read_bytes(),plain);plain.seek(0)
  with tarfile.open(fileobj=plain,mode='r:') as restored:
   members=restored.getmembers();assert {m.name for m in members}==set(expected) and all(m.isfile() for m in members)
   for member in members:
    h=hashlib.sha256()
    with restored.extractfile(member) as f:
     for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    assert h.hexdigest()==expected[member.name]
 # Wrong key must fail authentication; unverified plaintext is never parsed/extracted.
 with tempfile.TemporaryFile(dir=ROOT/'backups') as untrusted:
  try:decrypt(secrets.token_bytes(32),untrusted)
  except InvalidTag:pass
  else:raise AssertionError('Wrong key accepted')
 h=hashlib.sha256()
 with bundle.open('rb') as f:
  for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
 a.report.write_text(json.dumps({'snapshot':folder.name,'bundle':bundle.name,'bundle_sha256':h.hexdigest(),'encrypted_bytes':bundle.stat().st_size,'algorithm':'AES-256-GCM; random key and nonce per bundle; authenticated header','verified_files':len(expected),'matching_key_roundtrip':'passed','wrong_key_authentication':'rejected','local_permissions':'owner only; key in separate protected directory','off_host_transfer':False,'remaining':'Choose off-host destination and a separate protected key escrow; rehearsed local sealing does not prove remote restore or disaster recovery.'},indent=2)+'\n');print('PASS encrypted recovery bundle: authenticated roundtrip and all file hashes; wrong key rejected; no off-host copy')
except Exception:
 # Preserve any partial encrypted output and key for explicit inspection; never silently discard recovery material.
 raise
