"""Independent local queue scheduling and pause behavior without provider calls."""
import threading,time
from unittest.mock import patch
from app.db import require_isolated_test,connect
from app import library_worker,wiki
require_isolated_test()
with patch('app.library_worker.enabled',return_value=False),patch('app.library.scan') as scan,patch('app.pdf_extract.process_one') as pdf:
    assert library_worker.cycle(123)==123
    scan.assert_not_called();pdf.assert_not_called()
started=threading.Event();release=threading.Event()
def slow_scan():started.set();assert release.wait(10)
with connect() as db:db.execute("UPDATE wiki_questions SET state='failed' WHERE state='pending'")
with patch('app.library_worker.enabled',return_value=True),patch('app.library.scan',slow_scan),patch('app.pdf_extract.process_one',return_value=False),patch('app.ai_provider.settings',return_value={'enabled':True}):
    thread=threading.Thread(target=library_worker.cycle,args=(0,));thread.start()
    try:
        assert started.wait(5)
        before=time.monotonic();assert not wiki.answer_one();assert time.monotonic()-before<2
        library_worker.heartbeat()
        with connect() as db:assert db.execute("SELECT last_seen>now()-interval '5 seconds' AS fresh FROM service_status WHERE service='library-worker'").fetchone()['fresh']
    finally:release.set();thread.join(timeout=10)
    assert not thread.is_alive()
print('PASS independent local worker: indexing pause, PDF scheduling, responsive AI queue and heartbeat during a blocked scan')

from app.library_index import progress
with connect() as db:
    prior=db.execute("SELECT last_seen FROM service_status WHERE service='wiki-worker'").fetchone()
    job=db.execute("INSERT INTO library_index_jobs(mode) VALUES ('incremental') RETURNING id").fetchone()['id']
progress(job,1,1,0)
with connect() as db:
    assert db.execute("SELECT last_seen FROM service_status WHERE service='wiki-worker'").fetchone()==prior
    assert db.execute("SELECT last_seen>now()-interval '5 seconds' AS fresh FROM service_status WHERE service='library-worker'").fetchone()['fresh']
print('PASS index progress cannot mask an unavailable wiki worker')

# A PDF arriving after scan start must be served while the scan remains blocked.
started=threading.Event();release=threading.Event();pending=threading.Event();served=threading.Event();stop=threading.Event()
def independent_scan():started.set();assert release.wait(10)
def serve():
    if pending.is_set():served.set();pending.clear()
with patch('app.library_worker.enabled',return_value=True),patch('app.library.scan',side_effect=independent_scan),patch('app.pdf_extract.process_one',side_effect=serve):
    scan_thread=threading.Thread(target=library_worker.cycle,args=(0,));pdf_thread=threading.Thread(target=library_worker.pdf_loop,args=(stop,.05))
    scan_thread.start();pdf_thread.start()
    try:
        assert started.wait(5);pending.set();assert served.wait(2);assert not release.is_set()
    finally:release.set();stop.set();scan_thread.join(timeout=10);pdf_thread.join(timeout=5)
    assert not scan_thread.is_alive() and not pdf_thread.is_alive()
# The independent PDF loop obeys the same local-index pause.
stop=threading.Event()
with patch('app.library_worker.enabled',return_value=False),patch('app.pdf_extract.process_one') as pdf:
    thread=threading.Thread(target=library_worker.pdf_loop,args=(stop,.05));thread.start();time.sleep(.1);stop.set();thread.join(timeout=2);pdf.assert_not_called()
print('PASS independent bounded PDF loop: during-scan arrival served, pause enforced and clean shutdown')
