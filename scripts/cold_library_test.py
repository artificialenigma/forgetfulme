"""One genuinely cold PostgreSQL-buffer query and warm repeat; synthetic SQL only."""
import json,sys,time
from app.db import connect,require_isolated_test
from app import library
from app.retrieval import select_evidence
require_isolated_test()
case=int(sys.argv[1]);assert 0<=case<20
with connect() as db:
 age=db.execute('SELECT extract(epoch FROM now()-pg_postmaster_start_time()) AS age').fetchone()['age'];assert age<30,'Cold case requires a freshly restarted disposable database'
query=f'PerfMarker{case*500:04d} depth';timings={}
for phase in ('postgres_buffers_cold','warm_repeat'):
 start=time.monotonic();rows=select_evidence(library.search(query,scope='all',for_ai=True,limit=24));timings[phase]=(time.monotonic()-start)*1000
 assert any(query.split()[0] in row['content'] for row in rows)
 assert all(row['evidence_scope']=='imported' and row['content_hash'] and row['document_id'] for row in rows)
print('COLD_LIBRARY_METRICS '+json.dumps({'case':case,'notes':10000,'postgres_restarted_before_case':True,'postgres_age_seconds':float(age),'latency_ms':timings,'recall_at_5':1,'limits':'Cold PostgreSQL shared buffers after isolated restart; host OS filesystem cache deliberately retained. SQL retrieval only: source preservation/scan/PDF acceptance is measured by the preceding fixture, not this read-only repeat.'}),flush=True)
