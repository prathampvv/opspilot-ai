import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Database,Server,HardDrive,ArrowUpRight,Moon,Sun,Play,Check,Clock,BookOpen,Terminal} from 'lucide-react'
import './desk.css'

type Scenario={key:string,title:string,service:string,description:string,severity:string,logs:string}
type Result={cached:boolean,report:{
 triage:{category:string,suggested_severity:string,rationale:string,severity_review_required:boolean},
 rag:{model:string,hypothesis:string,citation:null|{code:string,quote:string},citation_status:string,
 retrieved:{code:string,title:string,guidance:string,similarity:number}[]},
 decision:{status:string,uncertainty?:string,next_check:string}
}}
const base=import.meta.env.DEV?'':'https://opspilot-api-prathampvv.onrender.com'
async function request(path:string,signal:AbortSignal,post=false){
 const r=await fetch(base+'/api/scenarios'+path,{signal,...(post?{method:'POST',headers:{'X-OpsPilot-Demo':'1'}}:{})})
 if(r.status===429)throw Error('The demo is busy or has reached its shared limit. Wait 30 seconds before retrying. Daily limits may take longer.')
 if(!r.ok)throw Error('Service unavailable. Try again shortly.')
 return r.json()
}
function Findings({data}:{data:Result}){
 const {triage:t,rag:r,decision:d}=data.report
 return <section className="report">
 <div className="line"><small>{data.cached?'Cached report':'Fresh report'} · {r.model}</small>
 {t.severity_review_required&&<strong className="review">Review required</strong>}</div>
 <h2>{({saturation_observed:'Pool saturation observed',hypothesis_only:'Unconfirmed hypothesis',needs_review:'Evidence needs review'} as Record<string,string>)[d.status]||'Investigation report'}</h2>
 <p>{r.hypothesis}</p>{d.uncertainty&&<p className="warn">{d.uncertainty}</p>}
 <details><summary>Triage · {t.category} · suggested {t.suggested_severity}</summary><p>{t.rationale}</p></details>
 {r.citation&&r.citation_status==='matched'?<blockquote><b>{r.citation.code} · Matched quotation</b><br/>{r.citation.quote}</blockquote>:<p>No verified runbook quotation.</p>}
 <h3>Next check</h3><p>{d.next_check}</p>
 <h3><BookOpen size={16}/> Retrieved runbooks</h3>
 {r.retrieved.map(x=><details key={x.code}><summary>{x.code} · {x.title}</summary><p>{x.guidance}</p><small>Cosine similarity {x.similarity.toFixed(3)}</small></details>)}
 </section>
}
function App(){
 const [dark,theme]=useState(localStorage.getItem('op-demo')==='dark')
 const [list,setList]=useState<Scenario[]>([]),[index,select]=useState(0)
 const [err,error]=useState(''),[busy,setBusy]=useState(false)
 const [reports,save]=useState<Record<string,Result>>({})
 const [wait,tick]=useState(0),[retry,reset]=useState(0)
 const item=list[index],result=reports[item?.key]
 useEffect(()=>{
  const ac=new AbortController()
  const timer=setTimeout(()=>ac.abort(),120000)
  request('',ac.signal).then(data=>{
   if(!Array.isArray(data)||!data.length)throw Error()
   setList(data)
  }).catch(()=>error('Could not reach the demo API. Retry after the service wakes up.')).finally(()=>clearTimeout(timer))
  return ()=>{clearTimeout(timer);ac.abort()}
 },[retry])
 useEffect(()=>{if(wait){const t=setTimeout(()=>tick(wait-1),1000);return ()=>clearTimeout(t)}},[wait])
 async function run(){
  if(busy||wait)return
  setBusy(true);error('')
  try{
   const data:Result=await request('/'+encodeURIComponent(item.key)+'/investigate',AbortSignal.timeout(200000),true)
   if(!data.report?.rag?.retrieved)throw Error()
   save(prev=>({...prev,[item.key]:data}))
   if(!data.cached)tick(30)
  }catch(e){
   const limit=e instanceof Error&&e.message.startsWith('The demo')
   if(limit)tick(30)
   error(limit?e.message:'Investigation unavailable. Try again shortly.')
  }finally{setBusy(false)}
 }
 return <div className={dark?'dark app':'app'}>
 <header><nav><i/>OpsPilot<span>Incident desk</span><a href="https://github.com/prathampvv/opspilot-ai">GitHub <ArrowUpRight size={15}/></a>
 <button aria-label="Toggle theme" onClick={()=>{localStorage.setItem('op-demo',dark?'light':'dark');theme(!dark)}}>{dark?<Sun/>:<Moon/>}</button></nav></header>
 <main><div className="line"><small>Operations / Public demo</small><small className="signal">{list.length?'API connected':err?'Offline':'Connecting'}</small></div>
 <h1>Investigate an incident</h1>
 <p>Choose a synthetic incident and run a live AI investigation. No changes are made to services.</p>
 {!list.length&&!err&&<p role="status">Connecting to Render… The first request can take a minute.</p>}
 {item&&<div className="layout"><aside><small>Incident queue · {list.length}</small>
 {list.map((x,i)=>{const Icon=[Database,Server,HardDrive][i]||Server;return <button key={x.key} aria-pressed={index===i} disabled={busy} onClick={()=>{select(i);error('')}}>
 <small><Icon size={15}/> INC-00{i+1} <b className={x.severity}>{x.severity}</b>{reports[x.key]&&<Check size={15}/>}</small>
 <strong>{x.title}</strong><code>{x.service}</code></button>})}
 <p className="note">Reports stay in this tab until you refresh. The server can reuse a result for 15 minutes.</p></aside>
 <article><small>{item.service} / Reported {item.severity}</small><h2>{item.title}</h2><p>{item.description}</p>
 <pre><Terminal size={15}/> Incident logs{'\n'}{item.logs}</pre>
 <button className="run" disabled={busy||wait>0} onClick={run}>{busy||wait?<Clock size={16}/>:<Play size={15}/>}
 {busy?'Investigating…':wait?'Available in '+wait+'s':result?'Request report again':'Run investigation'}</button>
 <div aria-live="polite">{busy&&<p>Checking symptoms and runbook evidence…</p>}{err&&<p className="warn">{err}</p>}{result&&<Findings data={result}/>}</div>
 </article></div>}
 {!item&&err&&<><p role="alert">{err}</p><button className="run" onClick={()=>{error('');reset(retry+1)}}>Retry connection</button></>}
 <footer>OpsPilot · Built by Pratham Verma</footer></main></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
