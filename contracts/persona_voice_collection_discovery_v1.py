"""Local source discovery worker; no downloads, synthesis or scheduler creation.
Call from existing authorized wake only after integration ACK. Manual run is supported.
"""
import contextlib, hashlib, json, pathlib, sqlite3, time, urllib.request, urllib.error, uuid
from persona_voice_search_contract_v1 import request
def connect(db):
    return sqlite3.connect(db,timeout=10)
def setup(db):
    with contextlib.closing(connect(db)) as c,c:
        c.execute("CREATE TABLE IF NOT EXISTS collection_claim (id TEXT PRIMARY KEY, token TEXT NOT NULL, expires INTEGER NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS collection_receipt (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
def claim(db,ttl=120):
    setup(db);now=int(time.time());token=uuid.uuid4().hex
    with contextlib.closing(connect(db)) as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT d.id,d.payload FROM collection_demand d LEFT JOIN collection_claim l ON l.id=d.id WHERE d.status='PENDING_SOURCE_LOOKUP' AND (l.id IS NULL OR l.expires<=?) ORDER BY d.created,d.id LIMIT 1",(now,)).fetchone()
        if not row:c.commit();return None
        c.execute("INSERT OR REPLACE INTO collection_claim VALUES(?,?,?)",(row[0],token,now+ttl));c.commit()
    return {"id":row[0],"requirements":json.loads(row[1]),"token":token}
def ack(db,job,result):
    payload=json.dumps(result,sort_keys=True)
    with contextlib.closing(connect(db)) as c:
        c.execute("BEGIN IMMEDIATE")
        lease=c.execute("SELECT token,expires FROM collection_claim WHERE id=?",(job["id"],)).fetchone()
        if not lease or lease[0]!=job["token"] or lease[1]<int(time.time()):raise RuntimeError("stale claim")
        c.execute("INSERT INTO collection_receipt VALUES(?,?)",(job["id"],payload))
        c.execute("UPDATE collection_demand SET status=? WHERE id=?",(result["state"],job["id"]))
        c.execute("DELETE FROM collection_claim WHERE id=?",(job["id"],));c.commit()
def discover(dataset=542):
    if dataset not in (542,537,71490,107,108,540):raise ValueError("unsupported dataset")
    url="https://api.aihub.or.kr/info/%s.do"%dataset
    try:
        with urllib.request.urlopen(url,timeout=12) as r:
            b=r.read(4000001)
            return {"state":"HOLD_LIST_REVIEW","http":r.status,"dataset":dataset,"source":url,"response_sha256":hashlib.sha256(b).hexdigest(),"complete":len(b)<=4000000,"downloaded":0}
    except urllib.error.HTTPError as e:return {"state":"HOLD_PROVIDER_HTTP","http":e.code,"dataset":dataset,"source":url,"downloaded":0}
    except (OSError,ValueError) as e:return {"state":"HOLD_PROVIDER_CONNECTION","dataset":dataset,"source":url,"error_type":type(e).__name__,"downloaded":0}
def run_once(db):
    job=claim(db)
    if not job:return {"state":"NO_PENDING"}
    result=discover(542);ack(db,job,result)
    return {"request_id":job["id"],**result}
