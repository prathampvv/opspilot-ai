import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Moon,Sun,
  LayoutDashboard,
  TriangleAlert,
  ScanSearch,
  BookOpen,
  ShieldCheck,
  Workflow,
  Plus,
  RefreshCw,
  ChevronRight,
} from "lucide-react";
import { Search,ArrowUpRight } from "lucide-react";
import "./style.css";

const client = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
const tabs = [
  "Overview",
  "Incidents",
  "Investigations",
  "Knowledge base",
  "Approvals",
  "Automation",
];
const icons = [
  LayoutDashboard,
  TriangleAlert,
  ScanSearch,
  BookOpen,
  ShieldCheck,
  Workflow,
];
const levels = ["critical", "high", "medium", "low"];
type Incident = {
  id: number;
  title: string;
  service: string;
  severity: string;
  status: string;
  description: string;
  created_at: string;
};
type Row = Record<string, any>;
async function api(
  path: string,
  body?: unknown,
  key = "",
  method = body ? "POST" : "GET",
) {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (key) headers["X-Ops-Key"] = key;
  const response = await fetch("/api" + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw Error(
      typeof data?.detail === "string"
        ? data.detail
        : response.status === 422
          ? "Check field lengths and required inputs."
          : "API unavailable. Check FastAPI on port 8000.",
    );
  return data;
}
async function load(): Promise<Incident[]> {
  const rows: Incident[] = [];
  for (let i = 0; ; i += 100) {
    const page = await api("/incidents?limit=100&offset=" + i);
    rows.push(...page);
    if (page.length < 100) return rows;
  }
}
const when = (s: string) => new Date(s).toLocaleString();
function Desk({rows, preview, toggle,pick,go}:{rows:Incident[],preview:boolean,toggle:()=>void,pick:(id:number)=>void,go:(i:number)=>void}){
 const [focus,setFocus]=useState<number>(),[scope,setScope]=useState("Active"),[term,setTerm]=useState("")
 const [day,chooseDay]=useState("")
 const active=rows.filter(x=>x.status!=="resolved")
 const sets:Record<string,Incident[]>={Active:active,Critical:active.filter(x=>x.severity==="critical"),Investigating:active.filter(x=>x.status==="investigating"),Resolved:rows.filter(x=>x.status==="resolved"),All:rows}
 const shown=sets[scope].filter(x=>!day||new Date(x.created_at).toDateString()===day).filter(x=>[x.id,x.title,x.service,x.severity].join(" ").toLowerCase().includes(term.toLowerCase()))
 const item=shown.find(x=>x.id===focus)??shown[0]
 const last=useQuery<Row[]>({queryKey:["summary",item?.id],queryFn:()=>api('/incidents/'+item!.id+'/investigations?limit=1'),enabled:!!item&&!preview,refetchInterval:30000})
 const report=preview?null:last.data?.[0]?.report
 const q=useQuery<Row>({queryKey:["operations"],queryFn:()=>api("/operations"),enabled:!preview,refetchInterval:30000})
 const d=q.data
 const days=Array.from({length:7},(_,i)=>{
  const date=new Date();date.setDate(date.getDate()-6+i)
  const events=rows.filter(r=>new Date(r.created_at).toDateString()===date.toDateString())
  return {date,events}
 })
 return <>
 <div className="strap"><span>{preview?"Sample workspace · Read only":"Local workspace · Simulation only"}</span>
 <button onClick={toggle}>{preview?"Return to live data":"Preview sample data"}</button></div>
 <div className="desk">
 <div className="ledger">
 <div className="filters">{Object.entries(sets).map(([s,l])=><button key={s} aria-pressed={scope===s} onClick={()=>{setScope(s);chooseDay("")}}>{s} <em>{l.length}</em></button>)}</div>
 <div className="search"><Search size={16}/><input aria-label="Search queue" placeholder="Filter by incident, service or severity" value={term} onChange={e=>setTerm(e.target.value)}/>{day&&<button onClick={()=>chooseDay("")}>{day.slice(0,10)} ×</button>}{term&&<button onClick={()=>setTerm("")}>Clear</button>}</div>
 <div className="entry labels"><span>Priority</span><span>Incident / Service</span><span>Status</span><span>Opened</span></div>
 {shown.map(x=><button key={x.id} className="entry" aria-pressed={item.id===x.id} onClick={()=>setFocus(x.id)}>
 <span className={x.severity}><i/> {x.severity}</span>
 <span><b>{x.title}</b><small>INC-{String(x.id).padStart(3,"0")} · {x.service}</small></span>
 <span className="capitalize">{x.status}</span>
 <time title={when(x.created_at)}>{new Date(x.created_at).toLocaleDateString('en-GB',{day:'numeric',month:'short'})}</time>
 </button>)}
 {!shown.length&&<p className="my-8">No matching incidents. Try another filter.</p>}
 <div className="week"><div className="between"><h2>Incidents opened</h2><small>Last 7 days · {days.reduce((n,d)=>n+d.events.length,0)} total</small></div>
 <div className="days">{days.map(({date,events})=><button key={date.toDateString()} title={date.toDateString()} aria-pressed={day===date.toDateString()} onClick={()=>{chooseDay(day===date.toDateString()?"":date.toDateString());setTerm("");setScope("All")}}>
 <b>{events.length}</b>
 <div className="bar"><i style={{height:events.length/Math.max(1,...days.map(d=>d.events.length))*100+"%"}}/></div>
 <small>{date.toLocaleDateString('en-GB',{weekday:'short'})}</small>
 </button>)}</div>
 </div></div>
 <section className="inspect">{item?<><div className="between"><small>INC-{String(item.id).padStart(3,'0')}</small><small>{item.service}</small></div>
 <h2>{item.title}</h2>
 {preview?<p>Sample incident · {item.status}</p>:<>
 <details key={item.id}><summary>Incident description</summary><p>{item.description}</p></details>
 {report?<><div className="between"><small>Latest investigation</small><small>{(report.elapsed_ms/1000).toFixed(1)} s</small></div>
 <h3>{report.decision.status==='saturation_observed'?'Pool saturation observed':report.decision.status==='needs_review'?'Manual review needed':'Cause unconfirmed'}</h3>
 {report.rag.citation&&<blockquote><b>{report.rag.citation.code}</b> · {report.rag.citation.quote}</blockquote>}
 <small>Next check</small><p>{report.rag.citation?.code==='CACHE-01'?'Check Redis availability, DNS resolution and client errors at the incident time.':report.decision.next_check}</p></>:<p>{last.isPending?"Checking history…":last.isError?"History unavailable":"No investigations yet."}</p>}
 <button className="ink" onClick={()=>pick(item.id)}>Open investigation <ArrowUpRight size={16}/></button></>}</>:<p>Select an incident to inspect it.</p>}
 </section>
 </div>
 {!preview&&<section className="ops"><div className="between"><h2>Operations</h2><small>{q.isError?"Metrics unavailable":d?"Checked "+new Date(q.dataUpdatedAt).toLocaleTimeString():"Checking services…"}</small></div>
 {d&&!q.isError&&<><div className="services">{Object.entries(d.services).map(([name,ok])=><span key={name}><i className={ok?"up":"down"}/>{name} · {ok?"reachable":"offline"}</span>)}</div>
 <div className="metrics">{[["Pending approvals",d.pending],["Queued",d.queued],["Running",d.running],["Failed jobs",d.failed],["Reports",d.reports],["Mean runtime",d.mean_seconds==null?"—":d.mean_seconds+" s"]].map(([label,value])=><div key={label}><small>{label}</small><b>{value}</b></div>)}</div>
 <button onClick={()=>go(4)}>Review approvals <ChevronRight size={14}/></button></>}</section>}
 </>
}
function Report({r}:{r:Row}){
  const {rag,decision,triage,reported_severity,elapsed_ms,input_truncated}=r.report
  const cite=rag.citation
  const redis=cite?.code==="CACHE-01"
  const heading=decision.status==="saturation_observed"?"Connection pool saturation observed":
    decision.status==="needs_review"?"Manual review needed":"Unconfirmed hypothesis"
  return <article className="review">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <small>INVESTIGATION #{r.id} · {when(r.created_at)}</small>
      <span className="pill">{(elapsed_ms/1000).toFixed(1)} s · {rag.model}</span>
    </div>
    <h2>{heading}</h2>
    <div className="flex flex-wrap gap-2">
      <span className="pill">AI category · {triage.category}</span>{redis&&<span className="pill">Runbook · cache</span>}
      <span className={'pill '+reported_severity}>Reported · {reported_severity}</span>
      <span className={'pill '+triage.suggested_severity}>AI · {triage.suggested_severity}</span>
      {input_truncated&&<span className="high">Partial input</span>}
    </div>
    <div className="reportGrid">
      <section><small>Model assessment</small><p>{rag.hypothesis}</p>
      {redis&&<p className="high">A connection failure alone cannot identify a DNS issue. Check service availability and name resolution separately.</p>}
      {decision.uncertainty&&<p className="high">{decision.uncertainty}</p>}</section>
      <section><small>Runbook evidence</small>
        {cite?<blockquote><b className="ok">{cite.code} · Matched quotation</b><p>{cite.quote}</p></blockquote>:<p>No verified quotation available.</p>}
      </section>
    </div>
    <div className="check"><small>Next check</small>{redis?"Compare Redis availability and connection counts with client errors at the incident time. Check DNS resolution from the affected service.":decision.next_check}</div>
    <details><summary>Retrieved runbooks · {rag.retrieved.length}</summary>
    <small>Cosine similarity measures text relevance, not diagnostic certainty.</small>
    {rag.retrieved.map((d:Row)=><div className="source" key={d.code}><b>{d.code} · {d.title}</b>
      <span className="ok"> {d.similarity.toFixed(3)}</span><p>{d.guidance}</p></div>)}</details>
    <details><summary>Raw report JSON</summary><pre>{JSON.stringify(r.report,null,2)}</pre></details>
  </article>
}

function examples():Incident[]{
  const cases=[
    ["Checkout latency above 2 s","checkout-api","high","investigating"],
    ["Session cache unavailable","auth","critical","open"],
    ["Delayed shipment updates","dispatch","medium","open"],
    ["Slow inventory queries","catalog","high","resolved"],
    ["Gateway returning 502","gateway","critical","investigating"],
    ["Disk capacity warning","storage","medium","resolved"],
    ["Report delivery delayed","analytics","low","open"],
    ["CPU spike after rollout","pricing","high","open"],
    ["Worker crash loop","queue-worker","medium","resolved"],
    ["Retry count elevated","notifications","low","resolved"],
    ["Expired sessions","auth","medium","open"],
    ["Database lock contention","orders","high","resolved"]]
  return cases.map(([title,service,severity,status],i)=>{
    const date=new Date()
    date.setHours((i*7+1)%24);date.setDate(date.getDate()-[0,0,0,1,2,2,3,3,3,4,5,6][i])
    return {id:i+1,title,service,severity,status,description:"Example only",created_at:date.toISOString()}
  })
}

function App() {
 const [dark,theme]=useState(()=>localStorage.getItem("ops-theme")==="dark")
 useEffect(()=>{document.documentElement.dataset.theme=dark?"dark":"light";localStorage.setItem("ops-theme",dark?"dark":"light")},[dark])

  const [demo,setDemo]=useState(false)


  const [tab, T] = useState(0),
    [id, I] = useState(0),
    [query, Q] = useState(""),
    [filter, F] = useState("");
  const [create, C] = useState(false),
    [notice, N] = useState(""),
    [busy, B] = useState(false);
  const [logs, L] = useState(""),
    [job, J] = useState(localStorage.getItem("job") || "");
  const [docs, D] = useState<Row[]>([]),
    [key, K] = useState(""),
    [a, A] = useState<Row | null>(null);
  const incidents = useQuery({
    queryKey: ["list"],
    queryFn: load,
    refetchInterval: 20000,
  });
  const ready = useQuery({
    queryKey: ["ready"],
    queryFn: () => api("/ready"),
    refetchInterval: 15000,
  });
  const preview=demo&&tab===0; const rows = preview ? examples() : incidents.data || [],
    selected = incidents.data?.find((x) => x.id === id) || incidents.data?.[0];
  const path = "/incidents/" + selected?.id;
  const history = useQuery<Row[]>({
    queryKey: ["history", path],
    queryFn: () => api(path + "/investigations?limit=50"),
    enabled: !!selected && tab === 2,
  });
  const task = useQuery<Row>({
    queryKey: ["job", job],
    queryFn: () => api("/jobs/" + encodeURIComponent(job)),
    enabled: !!job,
    refetchInterval: (q) =>
      q.state.error || ["completed", "failed"].includes(q.state.data?.status)
        ? false
        : 3000,
  });
  useEffect(() => {
    if (task.data?.status === "completed")
      void client.invalidateQueries({ queryKey: ["history"] });
  }, [task.data?.status, job]);
  function go(i: number) {
    T(i);setDemo(false);
    N("");
    C(false);
    K("");
    A(null);
  }
  async function run(fn: () => Promise<void>) {
    B(true);
    N("");
    try {
      await fn();
    } catch (e) {
      N((e as Error).message);
    } finally {
      B(false);
    }
  }
  const filtered = rows.filter(
    (r) =>
      (!filter || r.status === filter) &&
      [r.title, r.service, r.id, r.severity]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const pick = (i: number) => {
    I(i);
    L("");
    go(2);
  };
  const track = (v: string) => {
    J(v);
    localStorage.setItem("job", v);
  };
  const mode = tab === 4 || tab === 5;
  return (
    <div className="shell" data-page={tab}>
      <aside>
        <div className="brand">
          <svg width="29" height="29" viewBox="0 0 32 32" fill="#ff6739"><path d="M0 27 11 5h6L6 27zm10 0L21 5h6L16 27zm10 0 6-12 6 12z"/></svg>
          OpsPilot
        </div>
        <nav>
          {tabs.map((name, i) => {
            const Icon = icons[i];
            return (
              <button
                key={name}
                className={tab === i ? "active" : ""}
                onClick={() => go(i)}
              >
                <Icon size={17} />
                {name}
              </button>
            );
          })}
        </nav>
      <span className="local">{ready.isSuccess?"● API ready":"○ Check API"}</span><button type="button" className="theme" aria-label={dark?"Use light theme":"Use dark theme"} title={dark?"Use light theme":"Use dark theme"} onClick={()=>theme(!dark)}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button></aside>
      <main>
        <div className="flex flex-wrap items-center justify-between gap-3 my-7">
          <h1>{tab === 0 ? "Incident desk" : tabs[tab]}</h1>
          <div className="flex gap-2">
            <button
              aria-label="Refresh"
              onClick={() => client.invalidateQueries()}
            >
              <RefreshCw size={16} />
            </button>
            <button
              className="primary"
              onClick={() => {
                go(1);
                C(true);
              }}
            >
              <Plus size={16} />
              New incident
            </button>
          </div>
        </div>
        {busy && <p role="status">Working…</p>}
        {notice && <p role="alert">{notice}</p>}
        {incidents.isError && <p role="alert">{incidents.error.message}</p>}
        {create && (
          <article>
            <h2>New incident</h2>
            <form
              className="grid gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                const data = Object.fromEntries(new FormData(e.currentTarget));
                void run(async () => pick((await api("/incidents", data)).id));
              }}
            >
              <input
                required
                name="title"
                placeholder="Incident title"
                maxLength={150}
              />
              <input
                name="service"
                required
                placeholder="Affected service"
                maxLength={80}
              />
              <select name="severity" defaultValue="medium">
                {levels.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
              <textarea
                required
                name="description"
                placeholder="What happened?"
                maxLength={10000}
              />
              <div className="flex gap-2">
                <button disabled={busy} className="primary">
                  Create incident
                </button>
                <button type="button" onClick={() => C(false)}>
                  Cancel
                </button>
              </div>
            </form>
          </article>
        )}
        {tab===0 && (preview||incidents.data?<Desk key={String(preview)} rows={rows} preview={preview} toggle={()=>setDemo(!demo)} pick={pick} go={go}/>:<p>{incidents.isPending?"Loading incidents…":"Waiting for the API"}</p>)}
        {tab===1 && (
          <article>
            <h2>{tab ? "Incident queue" : "Recent incidents"}</h2>
            {tab === 1 && (
              <div className="flex flex-wrap gap-2 mb-4">
                <input
                  placeholder="Search title, service or ID"
                  value={query}
                  onChange={(e) => Q(e.target.value)}
                />
                <select value={filter} onChange={(e) => F(e.target.value)}>
                  <option value="">All statuses</option>
                  {["open", "investigating", "resolved"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </div>
            )}
            {(tab ? filtered : rows.slice(0, 6)).map((x) => (
              <button key={x.id} disabled={preview} className="row" onClick={() => pick(x.id)}>
                <span className={x.severity}>● {x.severity}</span>
                <div className="flex-1">
                  {x.title}
                  <small>
                    #{x.id} · {x.service} · {when(x.created_at)}
                  </small>
                </div>
                <span>{x.status}</span>
                {!preview&&<ChevronRight size={16} />}
              </button>
            ))}
            {!preview && incidents.isSuccess && !(tab ? filtered : rows).length && (
              <p>No matching incidents.</p>
            )}
          </article>
        )}
        {tab === 2 && (
          <>
            {selected ? (
              <article>
                <select
                  value={selected.id}
                  onChange={(e) => pick(Number(e.target.value))}
                >
                  {rows.map((x) => (
                    <option key={x.id} value={x.id}>
                      #{x.id} · {x.title}
                    </option>
                  ))}
                </select>
                <p>{selected.description}</p>
                <div className="flex flex-wrap gap-3 items-center">
                  Status
                  <select
                    disabled={busy}
                    value={selected.status}
                    onChange={(e) => {
                      const status = e.target.value;
                      void run(async () => {
                        await api(path, { status }, "", "PATCH");
                        await incidents.refetch();
                      });
                    }}
                  >
                    {["open", "investigating", "resolved"].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </div>
                <textarea rows={2} value={logs} onChange={e=>L(e.target.value)} maxLength={1200} placeholder="Optional · Paste up to 1,200 characters of logs" />
                <button
                  className="primary"
                  disabled={busy || selected.status === "resolved"}
                  onClick={() =>
                    run(async () => {
                      const j = await api(path + "/jobs", { logs });
                      track(j.id);
                      L("");
                      N(j.warning || "Job submitted");
                    })
                  }
                >
                  Queue investigation
                </button>
              </article>
            ) : (
              <p>Select or create an incident.</p>
            )}
            <article>
              <details open={task.data?.status==="running"||task.data?.status==="queued"}><summary>Job tracker · {task.data?.status||"Look up a job"}</summary>
              <form
                className="flex flex-wrap gap-2"
                key={job}
                onSubmit={(e) => {
                  e.preventDefault();
                  track(
                    String(new FormData(e.currentTarget).get("job")).trim(),
                  );
                }}
              >
                <input
                  className="flex-1"
                  name="job"
                  defaultValue={job}
                  required
                  placeholder="Job UUID"
                />
                <button>Track</button>
              </form>
              {task.isError && <p role="alert">{task.error.message}</p>}
              {task.data && (
                <div className="mt-4">
                  {["running","queued"].includes(task.data.status)&&<progress aria-label="Investigation in progress"/>}
                  Incident #{task.data.incident_id} · {task.data.status} ·{" "}
                  {task.data.attempts} attempts {task.data.error}{" "}
                  {task.data.investigation_id && (
                    <button onClick={() => pick(task.data!.incident_id)}>
                      View investigation #{task.data.investigation_id}
                    </button>
                  )}
                </div>
              )}
            </details></article>
            <h2>Investigation history</h2>
            {history.isError && <p role="alert">{history.error.message}</p>}
            {history.data?.length === 0 && <p>No investigations yet.</p>}
            {history.data?.map((r) => (
              <Report key={r.id} r={r} />
            ))}
          </>
        )}
        {tab === 3 && (
          <>
            <article>
              <h2>Search engineering runbooks</h2>
              <form
                className="flex flex-wrap gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  const q = String(new FormData(e.currentTarget).get("q"));
                  D([]);
                  void run(async () =>
                    D(await api("/runbooks/search?q=" + encodeURIComponent(q))),
                  );
                }}
              >
                <input
                  className="flex-1"
                  name="q"
                  minLength={3}
                  maxLength={500}
                  required
                  placeholder="Describe a symptom"
                />
                <button className="primary" disabled={busy}>
                  Search
                </button>
              </form>
            </article>
            {docs.map((d) => (
              <article key={d.code}>
                <small>
                  {d.code} · Similarity {d.similarity.toFixed(3)}
                </small>
                <h3>{d.title}</h3>
                <p>{d.guidance}</p>
              </article>
            ))}
          </>
        )}
        {mode && (
          <>
            <article className="access">
              <h2>
                {tab === 4 ? "Review a simulation" : "Approval audit trail"}
              </h2>
              <p>
                Use your local operator or reviewer key. The field clears when you leave.
              </p>
              <input
                type="password"
                autoComplete="off"
                aria-label="Local API key" placeholder="X-Ops-Key"
                value={key}
                onChange={(e) => {
                  K(e.target.value);
                  A(null);
                }}
              />
              {tab === 4 && <h3>Request approval</h3>}{tab === 4 && (
                <form
                  className="flex flex-wrap gap-2 mt-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const v = Number(new FormData(e.currentTarget).get("v"));
                    A(null);
                    void run(async () =>
                      A(
                        await api(
                          "/investigations/" + v + "/approval",
                          undefined,
                          key,
                          "POST",
                        ),
                      ),
                    );
                  }}
                >
                  <input
                    name="v"
                    type="number"
                    min="1"
                    required
                    placeholder="Investigation ID"
                  />
                  <button disabled={busy || !key}>Propose as operator</button>
                </form>
              )}
              <h3>Find an approval</h3><form
                className="flex flex-wrap gap-2 mt-4"
                onSubmit={(e) => {
                  e.preventDefault();
                  const id = Number(new FormData(e.currentTarget).get("id"));
                  A(null);
                  void run(async () =>
                    A(await api("/approvals/" + id, undefined, key)),
                  );
                }}
              >
                <input
                  name="id"
                  type="number"
                  min="1"
                  required
                  placeholder="Approval ID"
                />
                <button disabled={busy || !key}>Load approval</button>
              </form>
              {tab === 5 && (
                <p>
                  <a
                    href="http://localhost:5678/home/workflows"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open n8n workflows ↗
                  </a>
                </p>
              )}
            </article>
            {a && (
              <article>
                <small>
                  APPROVAL #{a.id} · INVESTIGATION #{a.investigation_id}
                </small>
                <h3>
                  {a.target} · {a.status}
                </h3>
                <p>
                  {a.action} ·{" "}
                  {a.expired ? "Expired" : "Expires " + when(a.expires_at)}
                </p>
                {a.events?.map((ev: Row) => (
                  <p key={ev.id}>
                    {when(ev.created_at)} · {ev.actor} · {ev.event}
                    <br />
                    {ev.note}
                  </p>
                ))}
                {tab === 4 && a.status === "pending" && !a.expired && (
                  <div className="flex gap-2">
                    {["approve", "reject"].map((event) => (
                      <button
                        key={event}
                        disabled={busy}
                        onClick={() => {
                          const note = window.prompt(
                            event +
                              " " +
                              a.action +
                              " for " +
                              a.target +
                              "? Enter a review note (3–300 characters)",
                          );
                          if (!note) return;
                          void run(async () => {
                            const { investigation_id, action, target } = a;
                            A(
                              await api(
                                "/approvals/" + a.id + "/events",
                                {
                                  investigation_id,
                                  action,
                                  target,
                                  event,
                                  note,
                                },
                                key,
                              ),
                            );
                          });
                        }}
                      >
                        {event} as reviewer
                      </button>
                    ))}
                  </div>
                )}
              </article>
            )}
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <App />
  </QueryClientProvider>,
);
