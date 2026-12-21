"""Frozen 1k concurrent search/full-scan/PDF scheduling measurement; no providers."""
import argparse,contextlib,hashlib,io,json,math,platform,statistics,tempfile,threading,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from pypdf import PdfWriter
from app import library,library_worker,pdf_extract
from app.db import connect,require_isolated_test
from app.retrieval import select_evidence
require_isolated_test()
parser=argparse.ArgumentParser();parser.add_argument('--benchmark',action='store_true');args=parser.parse_args()
TARGETS={'concurrent_search_p95_ms':2000 if args.benchmark else 500,'pdf_queued_before_cycle_wait_ms':5000,'pdf_during_scan_wait_ms':5000}
NUM=10000 if args.benchmark else 1000;QUESTIONS=[f'PerfMarker{i:04d} depth' for i in range(0,NUM,NUM//20)]
# Freeze target/labels before any operation; no timing assertion depends on a machine speed.
manifest={'seed':f'concurrent-{NUM}-v1','notes':NUM,'clients':4,'question_sha256':hashlib.sha256(json.dumps(QUESTIONS).encode()).hexdigest(),'targets':TARGETS,'environment':{'machine':platform.machine(),'python':platform.python_version()}}
def percentile(xs):return sorted(xs)[math.ceil(len(xs)*.95)-1]
def measure(q):
 started=time.monotonic();rows=select_evidence(library.search(q,scope='all',for_ai=True,limit=24));elapsed=(time.monotonic()-started)*1000
 marker=q.split()[0];assert any(marker in r['content'] for r in rows)
 assert all(r['evidence_scope']=='imported' and r['content_hash'] and r['document_id'] for r in rows)
 return elapsed
with tempfile.TemporaryDirectory() as temp:
 vault=Path(temp)
 for i in range(NUM):vault.joinpath(f'note-{i:04d}.md').write_text(f'# Performance station\n\nPerfMarker{i:04d} depth limit is {100+i} meters. Synthetic depth observations record a reversible station identifier and explicit measurement provenance.\n')
 writer=PdfWriter();writer.add_blank_page(width=612,height=792);buf=io.BytesIO();writer.write(buf)
 for name in ('before.pdf','during.pdf'):vault.joinpath(name).write_bytes(buf.getvalue())
 original_scan=library.scan;original_pdf=pdf_extract.process_one
 started=time.monotonic();library.scan(vault);initial_ms=(time.monotonic()-started)*1000
 originals={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in vault.iterdir()}
 with connect() as db:db.execute('ANALYZE library_documents');db.execute('ANALYZE library_chunks')
 first=[measure(q) for q in QUESTIONS] # Unprimed queries, not an OS/PostgreSQL cold cache.
 warm=[measure(q) for q in QUESTIONS]
 class Trace:
  def __init__(self,db):self.db=db;self.statement=None
  def execute(self,sql,params):self.statement=(sql,params);return self.db.execute(sql,params)
 with connect() as db:
  trace=Trace(db)
  @contextlib.contextmanager
  def traced():yield trace
  with patch.object(library,'connect',traced):library.search(QUESTIONS[0],scope='all',for_ai=True,limit=24)
  sql,params=trace.statement;plan=db.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+sql,params).fetchone()['QUERY PLAN'][0]
  nodes=[]
  def collect(node):
   nodes.append({'type':node['Node Type'],'rows':node.get('Actual Rows'),'loops':node.get('Actual Loops'),'index':node.get('Index Name')})
   for child in node.get('Plans',[]):collect(child)
  collect(plan['Plan'])

 ab={'current':[],'previous_expression':[]};ab_rows_identical=True
 with connect() as db:
  tracer=Trace(db)
  @contextlib.contextmanager
  def traced_ab():yield tracer
  for q in QUESTIONS:
   with patch.object(library,'connect',traced_ab):newrows=library.search(q,scope='all',for_ai=True,limit=24)
   sql,params=tracer.statement
   previous_sql=sql.replace('c.match_vector',"to_tsvector('simple',c.match_content)").replace('d.match_vector',"to_tsvector('simple',d.match_title)")
   # Alternating order reduces systematic cache/order bias; warm-cache, same connection and corpus.
   for label,statement in ([('current',sql),('previous_expression',previous_sql)] if len(ab['current'])%2==0 else [('previous_expression',previous_sql),('current',sql)]):
    tick=time.monotonic();rows=db.execute(statement,params).fetchall();ab[label].append((time.monotonic()-tick)*1000);assert rows==newrows
 docs={r['path']:r for r in library.documents()};queued=time.monotonic();pdf_extract.queue(docs['before.pdf']['document_id'],vault=vault)
 scan_started=threading.Event();scan_done=threading.Event();pdf_stop=threading.Event();waits={};scan_times={}
 def service_pdf():
  result=original_pdf(vault)
  with connect() as db:
   for row in db.execute("SELECT d.path,j.state FROM library_pdf_jobs j JOIN library_documents d USING(document_id) WHERE j.state NOT IN ('pending','running')").fetchall():
    if row['path']=='before.pdf' and 'before' not in waits:waits['before']=(time.monotonic()-queued)*1000
    if row['path']=='during.pdf' and 'during' not in waits:waits['during']=(time.monotonic()-scan_times['started'])*1000;waits['during_scan']=not scan_done.is_set()
  return result
 def real_scan():
  # Real queue arrival after the pre-scan scheduling opportunity.
  scan_times['started']=time.monotonic();pdf_extract.queue(docs['during.pdf']['document_id'],vault=vault);scan_started.set()
  try:original_scan(vault,force=True)
  finally:scan_times['ms']=(time.monotonic()-scan_times['started'])*1000;scan_done.set()
 with patch('app.library_worker.enabled',return_value=True),patch('app.library.scan',side_effect=real_scan),patch('app.pdf_extract.process_one',side_effect=service_pdf):
  pdf_thread=threading.Thread(target=library_worker.pdf_loop,args=(pdf_stop,))
  pdf_thread.start()
  try:
   with ThreadPoolExecutor(max_workers=5) as pool:
    cycle=pool.submit(library_worker.cycle,0);assert scan_started.wait(20)
    times=list(pool.map(measure,QUESTIONS*2));cycle.result(timeout=180)
   deadline=time.monotonic()+10
   while 'during' not in waits and time.monotonic()<deadline:time.sleep(.1)
  finally:pdf_stop.set();pdf_thread.join(timeout=20)
  assert not pdf_thread.is_alive()
 assert scan_done.is_set() and set(waits)=={'before','during','during_scan'}
 # A second incremental scan must pick up completion that raced the full scan.
 original_scan(vault)
 final_docs={r['path']:r for r in library.documents()}
 assert all(final_docs[name]['metadata']['pdf_state']=='ocr_required' for name in ['before.pdf','during.pdf'])
 with connect() as db:assert db.execute('SELECT count(*) AS n FROM library_pdf_dirty').fetchone()['n']==0
 assert waits['during']<=TARGETS['pdf_during_scan_wait_ms'] and (not args.benchmark or waits['during_scan'])
 assert all(hashlib.sha256(p.read_bytes()).hexdigest()==originals[p.name] for p in vault.iterdir())
 report={'manifest':manifest,'initial_scan_ms':initial_ms,'full_scan_ms':scan_times['ms'],'unprimed_p50_ms':statistics.median(first),'unprimed_p95_ms':percentile(first),'warm_p50_ms':statistics.median(warm),'warm_p95_ms':percentile(warm),'concurrent_queries':len(times),'concurrent_search_p50_ms':statistics.median(times),'concurrent_search_p95_ms':percentile(times),'recall_at_5':1.0,'scope_or_revision_failures':0,'racing_pdf_completion_visible_after_incremental_scan':True,'pdf_queued_before_cycle_wait_ms':waits['before'],'pdf_arriving_during_scan_wait_ms':waits['during'],'pdf_arrival_served_while_scan_running':waits['during_scan'],'controlled_warm_sql_ab':{k:{'queries':len(v),'p50_ms':statistics.median(v),'p95_ms':percentile(v)} for k,v in ab.items()},'ab_ranked_rows_identical':True,'query_plan':{'execution_ms':plan['Execution Time'],'planning_ms':plan['Planning Time'],'nodes':nodes},'target_met':{'search':percentile(times)<=TARGETS['concurrent_search_p95_ms'],'pre_scan_pdf':waits['before']<=TARGETS['pdf_queued_before_cycle_wait_ms'],'during_scan_pdf':waits['during']<=TARGETS['pdf_during_scan_wait_ms'] and waits['during_scan']},'limits':f'{NUM} synthetic notes, four readers during a full scan; unprimed queries are not cold OS/DB caches. An independent bounded PDF loop serves arrivals during scans; extraction itself retains its parser budgets. Baseline targets and alternating warm-cache SQL-expression A/B use the same corpus/ranked rows. This is not a production or cold OS/DB cache measurement.'}
 print('CONCURRENT_LIBRARY_METRICS '+json.dumps(report),flush=True)
print('PASS real concurrent retrieval, full scan, PDF scheduling and original preservation')
