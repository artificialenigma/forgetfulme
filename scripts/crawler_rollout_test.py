#!/usr/bin/env python3
"""Exercise real isolated crawler replacement/rollback without live state or ports."""
import hashlib,json,secrets,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OLD='sha256:35eabc8e6da154873a6846bf95e6d11bb5bb1a97d129fa3d1efad21ba8bf81fe'
NEW='sha256:3e099e0a5b4ab2eb7c8e20d64be06d34ab626f4f36a2ec450f01e1d4bb1b7745'
TOKEN='synthetic-rollout-token-at-least-thirty-two-characters'
KEY='synthetic-rollout-jwt-key-at-least-thirty-two-characters'
def run(*args,check=True):
 r=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=150)
 if check and r.returncode:raise RuntimeError('Disposable Docker operation failed: '+args[0])
 return r.stdout

def inspect(name):return json.loads(run('inspect',name))[0]
def ready(name):
 end=time.monotonic()+90
 while time.monotonic()<end:
  r=subprocess.run(['docker','exec',name,'python','-c',"import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:11235/health',timeout=2).status==200"],capture_output=True,timeout=10)
  if not r.returncode:return
  time.sleep(1)
 raise RuntimeError('Fixture readiness failed')

def exercise(running,fail):
 prefix='forgetfulme-rollout-test-'+secrets.token_hex(6)
 crawler=prefix+'-crawler';worker=prefix+'-worker';network=prefix+'-net'
 original_env_hash=hashlib.sha256((ROOT/'.env').read_bytes()).hexdigest()
 try:
  run('network','create','--internal',network)
  run('create','--name',crawler,'--network','bridge','--restart','unless-stopped','--shm-size','1g','-e','CRAWL4AI_API_TOKEN='+TOKEN,'-e','SECRET_KEY='+KEY,OLD)
  run('network','connect','--alias',crawler,network,crawler)
  run('run','-d','--name',worker,'--network',network,'-e','CRAWL4AI_URL=http://'+crawler+':11235','-e','CRAWL4AI_API_TOKEN='+TOKEN,'forgetfulme-test:762a461c255a','python','-c','import time; time.sleep(600)')
  if running:run('start',crawler);ready(crawler)
  else:run('stop',worker)
  before=inspect(crawler); worker_before=inspect(worker)['State']['Running']
  config_before=subprocess.check_output(['docker','cp',crawler+':/app/config.yml','-'])
  command=['python3',str(ROOT/'scripts/deploy_crawler_candidate.py'),'--image',NEW,'--test-report',str(ROOT/'reports/new-base-crawler-check-2026-10-08.json'),'--modern-server','--isolated','--container',crawler,'--worker',worker,'--network',network]
  pre=subprocess.run(command+['--preflight'],capture_output=True,text=True,timeout=30);assert pre.returncode==0
  assert json.loads(pre.stdout)['running']==running
  result=subprocess.run(command+(['--test-startup-failure'] if fail else []),capture_output=True,text=True,timeout=180)
  after=inspect(crawler)
  assert hashlib.sha256((ROOT/'.env').read_bytes()).hexdigest()==original_env_hash
  assert inspect(worker)['State']['Running']==worker_before
  if fail:
   assert result.returncode!=0
   assert after['Image']==OLD and after['State']['Running']==running
   assert subprocess.check_output(['docker','cp',crawler+':/app/config.yml','-'])==config_before
  else:
   assert result.returncode==0 and after['Image']==NEW and after['State']['Running']
   ready(crawler)
   environment=dict(x.split('=',1) for x in after['Config']['Env']);assert environment['CRAWL4AI_API_TOKEN']==TOKEN and environment['SECRET_KEY']==KEY
   assert after['HostConfig']['RestartPolicy']['Name']=='unless-stopped'
   again=subprocess.run(command,capture_output=True,text=True,timeout=30);assert again.returncode==0 and json.loads(again.stdout)['result']=='already_installed'
   # Engine restart uses the same configured policy; explicit stop stays stopped.
   run('stop',crawler);assert not inspect(crawler)['State']['Running'];run('start',crawler);ready(crawler)
  return {'initial_running':running,'injected_failure':fail,'preflight':'passed','worker_state_preserved':True,'config_credentials_and_rollback':'passed','root_env_unchanged':True}
 finally:
  for name in run('ps','-a','--format','{{.Names}}').splitlines():
   if name.startswith(prefix):run('rm','-f',name,check=False)
  run('network','rm',network,check=False)

if __name__=='__main__':
 results=[]
 for running,fail in [(False,True),(True,True),(True,False)]:
  results.append(exercise(running,fail));print('PASS disposable rollout case',running,fail,flush=True)
 (ROOT/'reports/crawler-rollout-tests-2026-10-10.json').write_text(json.dumps({'candidate':NEW,'cases':results,'live_mounts':False,'providers':False},indent=2)+'\n')
