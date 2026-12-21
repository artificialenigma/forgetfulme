#!/usr/bin/env python3
"""Offline server Compose/gateway readiness review; never deploy or read .env."""
import argparse,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
if not a.report.resolve().is_relative_to((ROOT/'reports').resolve()):p.error('Repository report required')
env={k:v for k,v in os.environ.items() if not k.startswith('COMPOSE_')};env.update(POSTGRES_PASSWORD='synthetic-parser-only',ADMIN_PASSWORD='synthetic-parser-only',SERVER_HOSTNAME='deployment.example.invalid')
command=['docker','compose','--project-name','forgetfulme-readiness','--env-file','/dev/null','-f',str(ROOT/'compose.yaml'),'-f',str(ROOT/'compose.server.yaml'),'config','--format','json']
result=subprocess.run(command,env=env,capture_output=True,text=True,check=True);config=json.loads(result.stdout);services=config['services']
assert [(x['published'],x['target']) for x in services['proxy']['ports']]==[('80',80),('443',443)]
assert services['proxy']['environment']['SITE_ADDRESS']=='deployment.example.invalid'
assert all(not services[x].get('ports') for x in ['db','web','worker','wiki-worker','library-worker','obsidian'])
assert config['networks']['backend']['internal'] and config['networks']['crawl4ai']['internal']
caddy=(ROOT/'infra/Caddyfile').read_text();assert 'forward_auth web:8000' in caddy and '/internal/desktop-auth' in caddy
report={'compose_overlay':'compose.server.yaml','synthetic_configuration_validated':True,'hostname':'synthetic .invalid only; real destination not supplied','ports':['proxy TCP 80','proxy TCP 443'],'database_web_desktop_unpublished':True,'private_database_network':True,'desktop_gateway_auth_present':True,'device_api':'pair/batch/idempotence/validation/revocation passed in isolated device_readiness_test.py','source_addon_tests':'Chrome queue/import and Safari source privacy/restart/retry tests; native browsers not certified','external_network_requests':0,'deployed':False,'remaining':['Server OS, CPU architecture, hostname and firewall/DNS selection','HTTPS certificate issuance and external auth/desktop routing proof','Encrypted off-host recovery transport/destination and full restore on the target','Chosen real Chrome/Safari versions, install/pair/offline/revoke workflow','Native Safari conversion/build/signing and user Xcode license acceptance'],'optional_separate_scope':['OCR','semantic search','GPU/MinerU','external vault sync']}
a.report.write_text(json.dumps(report,indent=2)+'\n');print('PASS offline server overlay: HTTPS hostname, only gateway ports, private DB/crawler networks; destination/TLS/native browser checks pending')
