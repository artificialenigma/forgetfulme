#!/usr/bin/env python3
"""Record exact-image runtime packages/browser revisions offline, without environment."""
import argparse,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',required=True);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
if not re.fullmatch(r'sha256:[a-f0-9]{64}',a.image) or not a.output.resolve().is_relative_to((ROOT/'reports').resolve()):p.error('Exact image and repository report required')
probe='''import json,sys,platform,importlib.metadata as m,subprocess,pathlib,hashlib
packages=sorted({(d.metadata['Name'],d.version) for d in m.distributions() if d.metadata['Name']})
node=pathlib.Path('/usr/local/lib/python'+str(sys.version_info.major)+'.'+str(sys.version_info.minor)+'/site-packages/playwright/driver/node')
version=subprocess.check_output([str(node),'--version'],text=True).strip() if node.exists() else None
browsers=sorted(p.name for base in ['/home/appuser/.cache/ms-playwright','/ms-playwright'] if pathlib.Path(base).is_dir() for p in pathlib.Path(base).iterdir() if p.is_dir())
try:os_packages=subprocess.check_output(['dpkg-query','-W','-f=${Package} ${Version} ${Architecture}\\n'],text=True).splitlines()
except FileNotFoundError:os_packages=[]
source_hashes={}
for name in ['crawl4ai','unclecode-litellm','supervisor']:
 try:d=m.distribution(name)
 except m.PackageNotFoundError:continue
 h=hashlib.sha256()
 for f in sorted(d.files or [],key=str):
  if str(f).endswith('.py'):
   path=d.locate_file(f)
   if path.is_file():h.update(str(f).encode());h.update(path.read_bytes())
 source_hashes[name]=h.hexdigest()
print(json.dumps({'python':sys.version.split()[0],'architecture':platform.machine(),'python_distributions':packages,'os_packages':os_packages,'playwright_node':version,'browser_revisions':browsers,'selected_distribution_source_sha256':source_hashes}))'''
result=subprocess.run(['docker','run','--rm','--network','none','--entrypoint','python',a.image,'-c',probe],capture_output=True,text=True,check=True,timeout=90)
runtime=json.loads(result.stdout)
a.output.write_text(json.dumps({'image':a.image,'offline':True,'runtime':runtime,'limits':'Runtime inventory is not an advisory scan or proof that future mutable builds reproduce this image.'},indent=2)+'\n')
print(json.dumps({'image':a.image,'python':runtime['python'],'distributions':len(runtime['python_distributions']),'playwright_node':runtime['playwright_node']}))
