"""Cached health findings must always equal a full recomputation; indexed search keeps title matches."""
import json
from unittest.mock import patch
from app import library
from app.db import connect, require_isolated_test

require_isolated_test()
PREFIX = 'health-cache-fixture/'


def put(name, links=(), questions=(), digest='', title='Fixture', content='plain body'):
    path = PREFIX + name
    with connect() as db:
        db.execute("""INSERT INTO library_documents(path,title,match_title,origin,kind,fingerprint,content_hash,metadata)
            VALUES (%s,%s,%s,'imported','note','f',%s,%s::jsonb) ON CONFLICT(path) DO UPDATE SET metadata=excluded.metadata,content_hash=excluded.content_hash""",
                   (path, title, title.lower(), digest, json.dumps({'issues': [], 'links': list(links), 'questions': list(questions)})))
        db.execute('DELETE FROM library_chunks WHERE path=%s', (path,))
        db.execute("INSERT INTO library_chunks(path,heading,start_line,end_line,content,match_content) VALUES (%s,'',1,1,%s,%s)", (path, content, content))


def check():
    report, rows = library.health_report(), library.documents()
    assert report['issues'] == library.health(rows)
    assert report['questions'] == sum(len(r['metadata'].get('questions', [])) for r in rows)
    full = {r['path']: r for r in rows}
    listing = library.catalog()
    assert [r['path'] for r in listing] == [r['path'] for r in rows]
    assert all(full[r['path']][key] == value for r in listing for key, value in r.items())
    return [(i['path'].removeprefix(PREFIX), i['kind']) for i in report['issues'] if i['path'].startswith(PREFIX)]


try:
    put('a.md', links=['b', 'missing'], questions=['Why?'])
    put('sub/a.md', links=['b', 'missing'])  # same targets from another folder
    assert ('a.md', 'link') in check()
    unresolved = len(check())
    put('b.md', digest='same')
    assert len(check()) == unresolved - 2, 'New note must resolve links from both folders'
    put('c.md', digest='same')
    assert ('c.md', 'duplicate') in check()
    put('a.md', links=['b'])
    assert ('a.md', 'link') not in check(), 'Edited note must be reread'
    with connect() as db:
        db.execute('UPDATE library_documents SET present=false WHERE path=%s', (PREFIX + 'c.md',))
    assert not any(kind == 'duplicate' for _, kind in check())
    with connect() as db:
        db.execute('DELETE FROM library_documents WHERE path=%s', (PREFIX + 'b.md',))
    assert ('a.md', 'link') in check()
    # Unchanged catalogs reuse the result, and callers cannot alter the cached findings.
    with patch.object(library, 'health', side_effect=AssertionError('recomputed')):
        library.health_report()['issues'][0]['finding'] = 'changed by caller'
        assert 'finding' not in library.health_report()['issues'][0]
    put('title.md', title='Zebrafixture', content='nothing relevant')
    put('body.md', title='Other', content='zebrafixture appears in the body')
    found = {r['path'] for r in library.search('zebrafixture')}
    assert found == {PREFIX + 'title.md', PREFIX + 'body.md'}
    assert library.search('zebranomatch') == []
    print('Cached health equals full recomputation after add, edit, hide and delete; title and body search passed')
finally:
    with connect() as db:
        db.execute('DELETE FROM library_documents WHERE path LIKE %s', (PREFIX + '%',))
