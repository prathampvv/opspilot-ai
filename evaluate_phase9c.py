"""Run from OpsPilot root. Sequential, read-only evaluation of the local graph."""
import argparse, csv, hashlib, json, math, re, statistics, sys, time
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
APP=ROOT/'backend'/'app'
sys.path.insert(0,str(APP.parent))
# Five distinct symptoms per target, followed by out-of-scope controls.
groups=[
('DB-01','database','checkout',[
'Checkout stalls while waiting for a free PostgreSQL connection|Active connections 100/100',
'Orders fail to acquire a database client|Pool waiters 89; idle slots 0',
'Payment requests time out at the DB pool limit|acquire timeout 30s, max clients in use',
'No free SQL handles even though queries finish|pool available=0 checked_out=40 capacity=40',
'Checkout HTTP 503 with all database sessions leased|Active connections 50/50']),
('CACHE-01','cache','sessions',[
'Logins fail while opening Redis connections|ECONNREFUSED port 6379',
'Redis client cannot load session keys|Read timeout from cache host',
'Session store unavailable after DNS change|Redis endpoint lookup failed',
'Cart cache fails while PostgreSQL stays healthy|Redis connection reset by peer',
'Cached profile reads fail across replicas|cache socket timeout, retries exhausted']),
('CPU-01','infrastructure','render',[
'Processor usage stays near its limit|CPU 99%, run queue 24',
'Workers slow down under CPU quota|throttled CPU periods 83%',
'Host cannot schedule runnable tasks quickly|all cores busy, run queue rising',
'Image conversion consumes every CPU core|user time 98%, IO wait 0%',
'Compute saturation delays requests|CPU idle 0.2%, memory stable']),
('MEM-01','application','export',[
'Worker memory grows after each file export|RSS increases 40 MB per batch',
'Heap never returns to baseline after collection|retained objects rising hourly',
'Process consumes more memory under unchanged demand|resident bytes climb after each request',
'Application heap grows until worker restarts|heap after GC 220 MB to 900 MB',
'Memory stays allocated after clients disconnect|retained session objects steadily increase']),
('API-01','application','catalog',[
'Product endpoint tail latency rises|p99 duration 8s, status 200',
'Search API response time triples|p95 request duration 2600 ms',
'Catalog returns correct responses very slowly|trace dependency span 4 seconds',
'Request latency increased despite stable error rate|API p99 3.2s, queue wait 2.8s',
'Customers wait longer for product details|HTTP 200, p95 above latency budget']),
('DB-02','database','inventory',[
'Inventory updates deadlock in PostgreSQL|SQLSTATE 40P01',
'Two SQL transactions block each other|deadlock detected on row locks',
'PostgreSQL cancels a transaction after a lock cycle|transaction A waits on B and B on A',
'Concurrent stock updates abort repeatedly|database deadlock victim selected',
'Order and inventory transactions acquire locks in opposite order|ERROR 40P01 deadlock detected']),
('DISK-01','infrastructure','archive',[
'Archive writes fail because disk is full|No space left on device',
'Log rotation cannot create a file|ENOSPC /var/log',
'Volume reports free bytes but no remaining inodes|inode use 100%',
'Upload storage has reached capacity|filesystem free bytes 0',
'Backups fail on a full mount|write failed ENOSPC']),
('APP-01','application','mail',[
'Mail worker repeatedly exits on startup|restart count 18',
'Service never stays alive for a minute|container crash loop',
'Application restarts after every request|process exit code 1',
'Backend repeatedly fails startup probes|CrashLoopBackOff',
'Service process crashes and supervisor relaunches it|fatal startup exception repeated']),
('HTTP-01','network','edge',[
'Gateway returns bad gateway errors|HTTP 502 from reverse proxy',
'Ingress has no healthy upstreams|HTTP 503 service unavailable',
'Reverse proxy cannot reach backend replicas|502 upstream reset',
'Edge proxy rejects checkout requests|gateway 503 no available backend',
'Load balancer reports bad gateway|upstream closed connection, status 502']),
('REL-01','application','release',[
'Error rate rose immediately after rollout|new build failing, previous replicas healthy',
'Only canary deployment fails|version 14 errors 27%, version 13 errors 0%',
'Release regression after configuration change|new replicas missing required setting',
'New build breaks requests after deploy|old version unaffected',
'Recent rollout produces errors in one revision|release comparison shows regression']),
(None,None,'support',[
'Product name is misspelled|copy review requested',
'Customer asks for a refund|billing policy question',
'Update the team holiday calendar|calendar entry missing',
'Change the company logo color|design feedback',
'Visitor requests a translated invoice|language preference French'])]
impacts=[('high','Many users affected; partial outage.'),('critical','All customers blocked; no workaround.'),('medium','Small user group affected; workaround available.'),('low','Test environment only; no customers affected.'),('high','Widespread degradation; some requests succeed.')]
def cases():
    out=[]
    for j in range(5):
        for i,(code,category,service,items) in enumerate(groups):
            title,logs=items[j].split('|')
            severity,impact=impacts[(j+i)%5]
            n=len(out)+1
            out.append(dict(id=n,expected=code,category=category,severity=severity if code else None,
                incident=dict(id=-n,service=service,title=title,description=impact if code else 'Administrative request.'),logs=logs))
    return out

def tokens(s):
    return set(re.findall('[a-z0-9]+',s.lower()))-set('a an the on of after in for all no by with to and from or'.split())
def baseline(c,books):
    q=tokens(c['incident']['title']+' '+c['incident']['description']+' '+c['logs'])
    def score(b):
        t=tokens(b[1]+' '+b[2])
        return len(q&t)/math.sqrt(max(1,len(q)*len(t)))
    return [b[0] for b in sorted(books,key=score,reverse=True)[:3]]

def evaluate(c,books,invoke):
    r={**c,'keyword':baseline(c,books)}
    start=time.perf_counter()
    try:
        s=invoke(dict(incident=c['incident'].copy(),logs=c['logs']))
        rag=s['rag']
        citation=rag.get('citation') or {}
        quote=citation.get('quote','')
        valid=bool(quote and any(d['code']==citation.get('code') and quote in d['guidance'] for d in rag['retrieved']))
        r.update(ok=True,model=rag['model'],rank=[x['code'] for x in rag['retrieved']],
            predicted=s['triage']['category'],priority=s['triage']['suggested_severity'],
            citation=citation.get('code'),verified=valid,quote=quote,hypothesis=rag['hypothesis'],
            decision=s['decision']['status'],citation_status=rag['citation_status'])
    except Exception as e:
        r.update(ok=False,error=type(e).__name__,status=getattr(e,'status_code',None))
    r['seconds']=round(time.perf_counter()-start,3)
    return r

def summary(rows):
    pos=[r for r in rows if r['expected']]
    neg=[r for r in rows if not r['expected']]
    def rate(items,fn):
        return round(100*sum(bool(fn(x)) for x in items)/len(items),1) if items else None
    times=sorted(x['seconds'] for x in rows if x['ok'])
    return dict(attempted=len(rows),successful=len(times),errors=len(rows)-len(times),in_scope=len(pos),controls=len(neg),
        keyword_top1_pct=rate(pos,lambda r:r['keyword'][0]==r['expected']),
        keyword_top3_pct=rate(pos,lambda r:r['expected'] in r['keyword']),
        rag_top1_pct=rate(pos,lambda r:r['ok'] and r['rank'][:1]==[r['expected']]),
        rag_top3_pct=rate(pos,lambda r:r['ok'] and r['expected'] in r['rank'][:3]),
        category_pct=rate(pos,lambda r:r.get('predicted')==r['category']),
        severity_pct=rate(pos,lambda r:r.get('priority')==r['severity']),
        correct_source_and_quote_pct=rate(pos,lambda r:r.get('verified') and r.get('citation')==r['expected']),
        control_abstention_pct=rate(neg,lambda r:r.get('citation_status')=='abstained'),
        median_seconds=round(statistics.median(times),3) if times else None,
        p95_seconds=times[math.ceil(.95*len(times))-1] if times else None)

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2),encoding='utf8')
    tmp.replace(path)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--limit',type=int,default=3,choices=range(1,56),metavar='1-55')
    p.add_argument('--run',default='local')
    p.add_argument('--retry-errors',action='store_true')
    args=p.parse_args()
    if not re.fullmatch('[a-zA-Z0-9_-]{1,40}',args.run):p.error('Use a simple run name')
    books=json.loads((APP/'runbooks.json').read_text(encoding='utf8'))
    data=cases()
    out=ROOT/'evaluation'/args.run
    out.mkdir(parents=True,exist_ok=True)
    signature=hashlib.sha256(b''.join(f.read_bytes() for f in [Path(__file__),APP/'runbooks.json',APP/'pipeline.py',APP/'knowledge.py',APP/'investigation.py',APP/'decision.py'])).hexdigest()
    manifest=out/'manifest.json'
    if manifest.exists() and json.loads(manifest.read_text())['version']!=signature:
        sys.exit('Code changed. Use --run newname to keep results separate.')
    save(manifest,dict(version=signature,synthetic=True,cases=data))
    from app.pipeline import graph
    from app.db import engine
    from sqlalchemy import text
    from app.knowledge import LLM,MODEL
    import httpx
    with engine.connect() as conn:
        actual=conn.execute(text('SELECT code,title,guidance FROM runbooks')).all()
    if sorted(map(tuple,books))!=sorted(map(tuple,actual)):
        sys.exit('Runbooks differ from the bundled set. Check the knowledge index.')
    with httpx.Client(timeout=15,trust_env=False) as client:
        installed=client.get('http://127.0.0.1:11434/api/tags').raise_for_status().json()['models']
    digests={m['name']:m['digest'] for m in installed if m['name'] in (LLM,MODEL,MODEL+':latest')}
    if LLM not in digests or not ({MODEL,MODEL+':latest'}&digests.keys()):sys.exit('Check ollama list.')
    models=out/'models.json'
    if models.exists() and json.loads(models.read_text())!=digests:sys.exit('Models changed. Use --run newname.')
    save(models,digests)
    def export():
        rows=[json.loads(f.read_text(encoding='utf8')) for f in sorted(out.glob('case-*.json'))]
        s=summary(rows)
        save(out/'summary.json',s)
        fields='id expected keyword rank category predicted severity priority citation verified citation_status seconds ok error'.split()
        with (out/'results.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
            w.writeheader();w.writerows(rows)
        return s
    failures=0
    try:
        for c in data[:args.limit]:
            path=out/('case-%02d.json'%c['id'])
            if path.exists() and (not args.retry_errors or json.loads(path.read_text(encoding='utf8'))['ok']):continue
            print('Running',c['id'],'of',args.limit,c['incident']['title'],flush=True)
            row=evaluate(c,books,graph.invoke)
            row['utc']=datetime.now(timezone.utc).isoformat()
            if path.exists():
                save(out/('prior-%02d-%d.json'%(c['id'],time.time_ns())),json.loads(path.read_text(encoding='utf8')))
            save(path,row)
            export()
            print(row.get('rank',row.get('error')),row['seconds'],'s',flush=True)
            failures=0 if row['ok'] else failures+1
            if failures>=2:
                print('Paused after two errors. Check Ollama and retry with --retry-errors.');break
    except KeyboardInterrupt:
        print('Paused. Repeat the command to resume.')
    print(json.dumps(export(),indent=2),out)
if __name__=='__main__':main()
