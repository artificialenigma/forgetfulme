"""Navigation pages stay single, respect user edits, and pruning removes only safe old copies."""
import hashlib
import tempfile
from pathlib import Path
from app.db import connect, require_isolated_test
from app.publication import index_revisions, publish_index, publish_note, vault_key
from app.wiki import note_header

require_isolated_test()


def page(value, kind='index'):
    return note_header(kind, 'Fixture') + '# Fixture\n\n' + value + '\n'


with tempfile.TemporaryDirectory() as folder:
    vault = Path(folder)
    key = vault_key(vault)
    root = vault / 'Forgetful Me/wiki/library'
    target = root / 'Pages 001.md'
    try:
        for value in ('one', 'two', 'two', 'three', 'one'):
            assert publish_index(target, page(value), vault)['state'] == 'published'
            assert value in target.read_text() and [p.name for p in root.iterdir()] == ['Pages 001.md']
        with connect() as db:
            rows = db.execute('SELECT content_hash FROM library_publications WHERE vault_key=%s', (key,)).fetchall()
        assert rows == [{'content_hash': hashlib.sha256(target.read_bytes()).hexdigest()}]
        for text in (target.read_text() + 'my edit', page('mine').replace('reviewed: false', 'reviewed: true'), '# Personal note'):
            target.write_text(text)
            assert publish_index(target, page('later'), vault)['state'] == 'protected' and target.read_text() == text
        target.unlink()
        try:
            publish_index(target, page('x', 'source'), vault)
            raise AssertionError('Source notes must keep immutable revisions')
        except ValueError:
            pass
        # Copies left by the previous scheme: remove unedited ones, keep everything else.
        publish_note(target, page('v1'), vault=vault)
        old = [publish_note(target, page(value), vault=vault)['path'] for value in ('v2', 'v3', 'v4', 'v5')]
        source = publish_note(root / 'Source.md', page('s1', 'source'), vault=vault)
        source = publish_note(root / 'Source.md', page('s2', 'source'), vault=vault)['path']
        orphan = publish_note(root / 'Orphan.md', page('o1'), vault=vault)
        orphan = publish_note(root / 'Orphan.md', page('o2'), vault=vault)['path']
        (root / 'Orphan.md').unlink()
        (vault / old[0]).write_text((vault / old[0]).read_text() + 'edited')
        with connect() as db:
            db.execute('INSERT INTO library_overrides(path,project) VALUES (%s,%s)', (old[1], 'Kept'))
        assert publish_index(target, page('current'), vault)['state'] == 'published'
        with connect() as db:
            removable, kept = index_revisions(db, vault)
        assert sorted(removable) == sorted(old[2:]) and kept == 4, (removable, kept)
        assert (vault / source).exists() and (vault / orphan).exists()
        print('Navigation pages update in place, user changes are preserved, only safe old copies are removable')
    finally:
        with connect() as db:
            db.execute('DELETE FROM library_publications WHERE vault_key=%s', (key,))
            db.execute("DELETE FROM library_overrides WHERE project='Kept'")
