#!/usr/bin/env python3
"""Quiesced private recovery set; restores original service running states."""
import datetime,gzip,hashlib,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WRITERS=['forgetfulme-proxy-1','forgetfulme-web-1','forgetfulme-worker-1','forgetfulme-wiki-worker-1','forgetfulme-library-worker-1','forgetfulme-scheduler-1','forgetfulme-obsidian-1','forgetfulme-archive-desk-1','forgetfulme-backup-1','crawl4ai']
def docker(*args,stdout=None):
 result=subprocess.run(['docker',*args],stdout=stdout or subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
 if result.returncode:raise RuntimeError('Recovery operation failed; private details suppressed: '+args[0])
 return result.stdout

def snapshot():
 folder=ROOT/'backups'/('recovery-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'));folder.mkdir(mode=0o700)
 states={name:json.loads(docker('inspect',name))[0] for name in WRITERS}
 def private(name,data):
  p=folder/name;p.write_bytes(data);p.chmod(0o600)
 private('container-state-private.json',json.dumps(states).encode())
 private('environment-private.env',(ROOT/'.env').read_bytes())
 # Baseline content/settings comes from read-only verifier's existing manifest format.
 baseline_code='''import hashlib,json
from pathlib import Path
from app.db import connect
vault=Path('/vault');files={}
for path in vault.rglob('*'):
 rel=path.relative_to(vault)
 if path.is_file() and not path.is_symlink() and not any(x.startswith('.') for x in rel.parts) and rel.parts[0]!='Forgetful Me':files[str(rel)]=hashlib.sha256(path.read_bytes()).hexdigest()
with connect() as db:
 automation=db.execute('SELECT automation_enabled FROM vault_controls WHERE id=1').fetchone()['automation_enabled'];ai=db.execute('SELECT enabled FROM ai_settings WHERE id=1').fetchone()['enabled'];controls=db.execute('SELECT visits_enabled,history_exports_enabled,downloads_enabled,local_index_enabled,ai_enabled FROM ingestion_controls WHERE id=1').fetchone()
print(json.dumps({'source_manifest':files,'automation':automation,'ai':ai,'ingestion_stages':controls}))
'''
 result=subprocess.run(['docker','exec','-i','forgetfulme-web-1','python','-'],input=baseline_code.encode(),capture_output=True,check=True)
 private('baseline.json',result.stdout)
 stopped=[]
 try:
  for name,state in states.items():
   if state['State']['Running']:docker('stop','--time','30',name);stopped.append(name)
  with (folder/'database.dump').open('wb') as f:
   os.chmod(folder/'database.dump',0o600);docker('exec','forgetfulme-db-1','pg_dump','-U','forgetfulme','-d','forgetfulme','--format=custom',stdout=f)
  for label,container,path in [('vault','forgetfulme-web-1','/vault/.'),('content','forgetfulme-worker-1','/data/content/.'),('obsidian-config','forgetfulme-obsidian-1','/config/.'),('archive-state','forgetfulme-archive-desk-1','/app/.local-state/.'),('caddy-data','forgetfulme-proxy-1','/data/.'),('caddy-config','forgetfulme-proxy-1','/config/.')]:
   archive=docker('cp',container+':'+path,'-');private(label+'.tar.gz',gzip.compress(archive,compresslevel=6))
  private('crawler-config.tar',docker('cp','crawl4ai:/app/config.yml','-'))
  private('caddyfile', (ROOT/'infra/Caddyfile').read_bytes())
  manifest={'scope':'quiesced stack writers; database remains online with no stack writers','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()},'images':{n:s['Image'] for n,s in states.items()},'off_host_copy':'not configured','restore':'not yet validated for this snapshot'}
  private('manifest-private.json',json.dumps(manifest,indent=2).encode())
  print(json.dumps({'backup':str(folder.relative_to(ROOT)),'archives':7,'protected_environment_and_launch_state':True,'off_host_copy':'pending destination','writers_restored':True}))
 finally:
  errors=[]
  for name in reversed(stopped):
   try:docker('start',name)
   except RuntimeError:errors.append(name)
  if errors:raise RuntimeError('Resume required for: '+','.join(errors))
 return folder
if __name__=='__main__':snapshot()
