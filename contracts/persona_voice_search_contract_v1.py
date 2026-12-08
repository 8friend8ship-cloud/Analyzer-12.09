"""Metadata-only voice search and idempotent collection demand contract.

Local input: authorized VoicePack JSON index; never commit raw audio, credentials,
speaker mappings, private paths or private storyboard records to GitHub.
Existing scheduler owns invocation. No new timer, network or paid API here.
"""
import argparse, hashlib, json, pathlib, sqlite3, time, re, unicodedata, contextlib

ALIASES={"한국어":"ko-kr","여성":"female","여자":"female","남성":"male","남자":"male","인테리어":"interior_designer","밝은":"bright_clear","따뜻한":"warm_soft","차분한":"low_calm","노년":"65-74"}
def norm(s):
    return unicodedata.normalize("NFKC",str(s)).casefold().strip()
def tokens(s):
    return [ALIASES.get(t,t) for t in re.findall(r"[\w-]+",norm(s))]
def lookup(index,query,locale=None,age=None,gender=None,limit=10):
    rows=index["records"]
    ts=tokens(query)
    found=[]
    for r in rows:
        if locale and norm(r.get("locale",""))!=norm(locale):continue
        if age and norm(r.get("age_band",""))!=norm(age):continue
        if gender and norm(r.get("gender",""))!=norm(gender):continue
        fields=[r["persona_id"],r.get("summary",""),r.get("memo",""),*r.get("keywords",[])]
        hay=set(tokens(" ".join(map(str,fields))))
        if not all(t in hay for t in ts):continue
        score=100 if norm(query)==norm(r["persona_id"]) else len(ts)
        found.append((score,r["persona_id"],r))
    return [r for _,__,r in sorted(found,key=lambda x:(-x[0],x[1]))[:max(1,min(limit,50))]]
def enqueue(db,requirements):
    allowed=("locale","age_band","gender","voice_style","purpose")
    req={k:norm(requirements[k]) for k in allowed if requirements.get(k)}
    if not req.get("locale") or not req.get("purpose"):raise ValueError("locale and purpose required")
    payload=json.dumps(req,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    key=hashlib.sha256(payload.encode()).hexdigest()
    with contextlib.closing(sqlite3.connect(db,timeout=10)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS collection_demand (id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL, created INTEGER NOT NULL)")
        cur=conn.execute("INSERT OR IGNORE INTO collection_demand VALUES (?,?,?,?)",(key,payload,"PENDING_SOURCE_LOOKUP",int(time.time())))
        created=cur.rowcount==1
        state=conn.execute("SELECT status FROM collection_demand WHERE id=?",(key,)).fetchone()[0]
    return {"request_id":key,"created":created,"state":state}
def request(index,db,requirements):
    """Search before acquisition. A design hit never equals an approved voice."""
    q=requirements.get("voice_style","")
    matches=lookup(index,q,requirements.get("locale"),requirements.get("age_band"),requirements.get("gender"),50)
    approved=[r for r in matches if r.get("voice_binding")=="APPROVED_DISTINCT" and r.get("approval_receipt") and r.get("source_id") and r.get("rights_verified") is True and r.get("independent_voice_verified") is True]
    if approved:return {"state":"REUSE_APPROVED","source_id":approved[0]["source_id"],"persona_id":approved[0]["persona_id"]}
    return enqueue(db,requirements)
def due(db,limit=20):
    """Existing wake reads bounded pending requests; provider adapter must claim and ACK separately."""
    if not pathlib.Path(db).exists():return []
    with contextlib.closing(sqlite3.connect(db,timeout=10)) as c:
        return [{"request_id":i,"requirements":json.loads(p)} for i,p in c.execute("SELECT id,payload FROM collection_demand WHERE status='PENDING_SOURCE_LOOKUP' ORDER BY created,id LIMIT ?",(min(max(int(limit),1),20),))]
def main():
    p=argparse.ArgumentParser();p.add_argument("index");p.add_argument("db");p.add_argument("action",choices=["search","request","due"]);p.add_argument("value",nargs="?",default="");a=p.parse_args()
    if a.action=="due":out=due(a.db)
    else:
        idx=json.loads(pathlib.Path(a.index).read_text(encoding="utf-8"))
        out=lookup(idx,a.value) if a.action=="search" else request(idx,a.db,json.loads(a.value))
    print(json.dumps(out,ensure_ascii=True))
if __name__=="__main__":main()
