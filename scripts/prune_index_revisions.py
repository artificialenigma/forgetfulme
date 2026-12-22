"""Remove superseded copies of generated navigation pages; dry run unless --apply is given.

  docker compose exec -T worker python - < scripts/prune_index_revisions.py
  docker compose exec -T worker python - --apply < scripts/prune_index_revisions.py

Only unedited, unreviewed, unreferenced copies whose current page exists are removed.
Take a backup first: removal is permanent.
"""
import sys
from pathlib import Path
from app.db import connect
from app.publication import index_revisions, vault_key

VAULT = Path('/vault')
with connect() as db:
    # Same locks as indexing and publication, so neither runs during removal.
    db.execute('SELECT pg_advisory_xact_lock(418245)')
    db.execute('SELECT pg_advisory_xact_lock(418248)')
    old, kept = index_revisions(db, VAULT)
    size = sum((VAULT / path).stat().st_size for path in old)
    print(f'{len(old):,} old copies ({size / 1048576:,.0f} MB) can be removed; {kept:,} kept')
    if '--apply' in sys.argv:
        for path in old:
            (VAULT / path).unlink()
        db.execute('DELETE FROM library_path_history WHERE document_id IN (SELECT document_id FROM library_documents WHERE path=ANY(%s))', (old,))
        rows = db.execute('DELETE FROM library_documents WHERE path=ANY(%s)', (old,)).rowcount
        history = db.execute('DELETE FROM library_publications WHERE vault_key=%s AND destination_path=ANY(%s)', (vault_key(VAULT), old)).rowcount
        print(f'Removed files, {rows:,} index entries and {history:,} history records')
