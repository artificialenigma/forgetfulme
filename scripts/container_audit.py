#!/usr/bin/env python3
"""Exact-image Docker Scout audit; package/image metadata leaves for Docker Scout.

Use --image ROLE=sha256:... for a candidate, otherwise inspect running stack
images. Do not scan recovered private filesystem snapshots. Reports are dated
and image-bound; advisory counts are not exploitability determinations.
"""
import argparse,collections,datetime,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
NAMES=['forgetfulme-web-1','forgetfulme-db-1','forgetfulme-backup-1','forgetfulme-proxy-1','forgetfulme-obsidian-1','crawl4ai']
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--image',action='append',default=[],metavar='ROLE=sha256:ID')
 p.add_argument('--approve-metadata-transmission',action='store_true',help='Explicitly acknowledged external Docker Scout image/package metadata transmission; execution still requires the user approval when blocked')
 p.add_argument('--dry-run',action='store_true',help='Inspect identities and plan files locally; do not invoke Scout')
 a=p.parse_args();targets=[]
 for value in a.image:
  match=re.fullmatch(r'([a-z][a-z0-9-]{0,50})=(sha256:[a-f0-9]{64})',value)
  if not match:p.error('Use a safe role and exact local image ID')
  targets.append(match.groups())
 if not targets:
  for name in NAMES:
   image=subprocess.run(['docker','inspect','--format','{{.Image}}',name],capture_output=True,text=True,check=True).stdout.strip();targets.append((name,image))
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');entries=[];scanned={}
 if not a.dry_run and not a.approve_metadata_transmission:p.error('Docker Scout transmits metadata externally; obtain specific authorization before using --approve-metadata-transmission')
 if a.dry_run:
  print(json.dumps({'external_requests':0,'planned_images':[{'role':role,'image':image} for role,image in targets],'report_stamp':stamp}));return
 for name,image in targets:
  if image not in scanned:
   output=ROOT/'reports'/('container-audit-'+stamp+'-'+name+'-'+image[7:19]+'.sarif.json')
   result=subprocess.run(['docker','scout','cves','--format','sarif','--output',str(output),'local://'+image],capture_output=True,text=True)
   if result.returncode:
    log=Path('/tmp')/('forgetfulme-scout-'+stamp+'-'+name+'-private.log');log.write_text(result.stderr+result.stdout);log.chmod(0o600)
    scanned[image]={'image':image,'audit_state':'unavailable','exit_code':result.returncode}
   else:
    run=json.loads(output.read_text())['runs'][0];rules=run['tool']['driver'].get('rules',[])
    counts=collections.Counter(rule.get('properties',{}).get('cvssV3_severity','UNSPECIFIED') for rule in rules)
    scanned[image]={'image':image,'audit_state':'completed','report':str(output.relative_to(ROOT)),'advisory_counts':dict(counts),'unique_advisories':len(rules)}
  entries.append({'role':name,**scanned[image]});print(json.dumps(entries[-1]),flush=True)
 version=subprocess.run(['docker','scout','version'],capture_output=True,text=True)
 (ROOT/'reports'/('container-audit-summary-'+stamp+'.json')).write_text(json.dumps({'scanner':'Docker Scout','version':version.stdout.strip(),'scope':'exact local image IDs; explicit external image/package metadata transmission; no pulls/updates; advisory counts not exploitability','images':entries},indent=2)+'\n')
if __name__=='__main__':main()
