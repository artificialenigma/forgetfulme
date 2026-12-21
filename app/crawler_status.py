"""Credential-free status of the configured extraction dependency."""
import os
import urllib.error
import urllib.request
from app.db import connect
from app.crawl4ai_client import NoRedirect


def probe():
    endpoint=os.environ.get('CRAWL4AI_URL','').rstrip('/')
    if not endpoint:return 'not_configured'
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    token=os.environ.get('CRAWL4AI_API_TOKEN','')
    try:
        with opener.open(endpoint+'/health',timeout=2) as result:
            if result.status!=200:return 'unavailable'
        if not token:return 'authentication_failed'
        request=urllib.request.Request(endpoint+'/metrics',headers={'Authorization':'Bearer '+token})
        with opener.open(request,timeout=2) as result:
            return 'available' if result.status==200 else 'unavailable'
    except urllib.error.HTTPError as error:
        return 'authentication_failed' if error.code in (401,403) else 'unavailable'
    except Exception:
        return 'unavailable'


def record():
    import json
    state=probe()
    with connect() as db:
        db.execute("INSERT INTO service_status(service,details) VALUES ('crawler',%s::jsonb) ON CONFLICT(service) DO UPDATE SET last_seen=now(),details=excluded.details",(json.dumps({'state':state}),))
    return state
