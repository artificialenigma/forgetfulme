#!/usr/bin/env python3
"""Read-only legacy/unknown launch-shape preflights on stopped disposable fixtures."""
import hashlib,json,secrets,subprocess
from pathlib import Path
from crawler_rollout_test import run,inspect,OLD,NEW
ROOT=Path(__file__).resolve().parents[1];results=[]
for shape,cmd in [('legacy',['supervisord','-c','supervisord.conf']),('unknown',['unsupported-launch'])]:
 prefix='forgetfulme-rollout-test-'+secrets.token_hex(6);crawler=prefix+'-crawler';worker=prefix+'-worker';network=prefix+'-net'
 try:
  run('network','create','--internal',network)
  run('create','--name',crawler,'--network','bridge','--entrypoint','',OLD,*cmd);run('network','connect',network,crawler)
  run('create','--name',worker,'--network',network,'forgetfulme-test:b89625dac753','python','-c','pass')
  before=inspect(crawler);config=run('cp',crawler+':/app/config.yml','-')
  command=['python3',str(ROOT/'scripts/deploy_crawler_candidate.py'),'--image',NEW,'--test-report',str(ROOT/'reports/new-base-crawler-check-2026-10-08.json'),'--modern-server','--isolated','--container',crawler,'--worker',worker,'--network',network,'--preflight']
  result=subprocess.run(command,capture_output=True,text=True,timeout=30)
  assert (result.returncode==0)==(shape=='legacy')
  if shape=='legacy':assert json.loads(result.stdout)['launch']=='legacy'
  after=inspect(crawler);assert before==after and not inspect(worker)['State']['Running'] and config==run('cp',crawler+':/app/config.yml','-')
  results.append({'shape':shape,'preflight':'passed' if shape=='legacy' else 'rejected','read_only':True})
 finally:
  run('rm','-f',crawler,worker,check=False);run('network','rm',network,check=False)
(ROOT/'reports/crawler-preflight-tests-2026-10-10.json').write_text(json.dumps({'cases':results,'limits':'Stopped legacy/unknown launch-shape recognition and refusal; not a legacy-runtime upgrade matrix.'},indent=2)+'\n')
print('PASS read-only legacy preflight and unknown-shape rejection; stopped fixtures/config preserved')
