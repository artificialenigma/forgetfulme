#!/usr/bin/env python3
"""Test saved Archive Desk state through old/candidate/old runtimes offline."""
import argparse,io,json,re,secrets,subprocess,tarfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--backup-dir',type=Path,required=True);p.add_argument('--old-image',required=True);p.add_argument('--candidate',required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
if not a.backup_dir.resolve().is_relative_to((ROOT/'backups').resolve()) or not a.report.resolve().is_relative_to((ROOT/'reports').resolve()):p.error('Private repository backup and public report required')
if not all(re.fullmatch(r'sha256:[a-f0-9]{64}',x) for x in [a.old_image,a.candidate]):p.error('Exact local image IDs required')
archive=(a.backup_dir/'archive-state.tar.gz').read_bytes()
with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as t:
 if sum(m.size for m in t.getmembers())>3*1024**3:raise ValueError('State budget exceeded')
 if any(Path(m.name).is_absolute() or '..' in Path(m.name).parts for m in t.getmembers()):raise ValueError('Unsafe archive')
 regular=sum(m.isfile() for m in t.getmembers())
name='forgetfulme-archive-restore-'+secrets.token_hex(6);net=name+'-net';volume=name+'-state';created=[]
def run(*parts,input=None):
 r=subprocess.run(['docker',*parts],input=input,capture_output=True,timeout=120)
 if r.returncode:raise RuntimeError('Isolated archive operation failed: '+parts[0]+'; private diagnostics suppressed')
 return r.stdout
try:
 run('network','create','--internal',net);created.append(('network',net));run('volume','create',volume);created.append(('volume',volume))
 identity=json.loads(run('run','--rm','--network','none','--entrypoint','node',a.old_image,'-e','console.log(JSON.stringify([process.getuid(),process.getgid()]))'))
 extract="import io,tarfile,sys,os; t=tarfile.open(fileobj=io.BytesIO(sys.stdin.buffer.read()),mode='r:gz'); t.extractall('/restore',members=[m for m in t.getmembers() if m.isfile() or m.isdir()],filter='data'); uid,gid="+repr(identity)+"; [(os.chown(root,uid,gid),[os.chown(os.path.join(root,f),uid,gid) for f in files]) for root,dirs,files in os.walk('/restore')]"
 run('run','--rm','-i','--network','none','--user','root','--mount','type=volume,source='+volume+',target=/restore','forgetfulme-test:b89625dac753','python','-c',extract,input=archive)
 stages=[]
 for stage,image in [('original',a.old_image),('candidate',a.candidate),('rollback',a.old_image)]:
  run('run','-d','--name',name,'--network',net,'--shm-size','1g','--tmpfs','/tmp','-e','PORT=8765','-e','PUBLIC_PORT=8765','-e','HOST=0.0.0.0','--mount','type=volume,source='+volume+',target=/app/.local-state',image);created.append(('container',name))
  def ready():
   end=time.monotonic()+90
   while time.monotonic()<end:
    state=json.loads(run('inspect',name))[0]['State']
    if not state['Running']:raise RuntimeError('Copied-state archive exited before readiness')
    check=subprocess.run(['docker','exec',name,'node','-e',"Promise.all([fetch('http://127.0.0.1:8765/'),fetch('http://127.0.0.1:6080/vnc.html')]).then(r=>{if(r.some(x=>!x.ok))process.exit(1)}).catch(()=>process.exit(1))"],capture_output=True,timeout=10)
    if not check.returncode:return
    time.sleep(1)
   raise RuntimeError('Saved-state archive/noVNC readiness failed')
  ready();run('restart',name);ready()
  stages.append({'stage':stage,'image':image,'app_browser_startup_restart':'passed'})
  run('rm','-f',name);created.pop()
 a.report.write_text(json.dumps({'backup':a.backup_dir.name,'regular_state_files':regular,'stages':stages,'saved_state_reused_across_versions':True,'private_network':True,'published_ports':False,'providers':False,'limits':'Process/HTTP startup and restart; interactive authenticated-provider workflows and semantic state equivalence are not certified.'},indent=2)+'\n');print('PASS saved-state Archive Desk original/candidate/rollback startup and restart; no provider access')
except Exception:
 logs=subprocess.run(['docker','logs','--tail','120',name],capture_output=True);diagnostics=Path('/tmp')/(name+'-private.log');diagnostics.write_bytes(logs.stdout+logs.stderr);diagnostics.chmod(0o600);print('Private diagnostics: '+str(diagnostics));raise
finally:
 for kind,target in reversed(created):
  subprocess.run(['docker','rm','-f',target] if kind=='container' else ['docker',kind,'rm',target],capture_output=True)
