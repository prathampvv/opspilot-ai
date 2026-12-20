"""Fresh synthetic triage check. Run from OpsPilot root with Ollama available."""
import hashlib
import inspect
import json
import time
from pathlib import Path
from compare_phase9d import ROOT, NEW, trial
from compare_phase9d2 import score

# Ground truth is kept outside the model input. Three cases per impact level.
CASES = [
("network","critical","edge","Ingress rejects requests","Every production client gets a 502. No alternate route exists."),
("database","medium","billing","SQL lock waits during invoice export","Six merchants cannot export in bulk but can still download individual invoices."),
("cache","low","login","Redis session reads time out","Only the QA sandbox is affected. Live sign-ins are normal."),
("application","high","orders","Order process restarts after release","About half of live orders fail. Other shoppers can still place orders."),
("infrastructure","medium","reports","Disk quota reached","Two teams have switched to a spare volume to finish their reports."),
("cache","critical","identity","Session store refuses connections","Nobody can authenticate to the live platform. There is no other sign-in method."),
("network","high","proxy","Intermittent gateway failures","Across all regions roughly one in three requests fails while the rest succeed."),
("application","low","imports","Parser crashes on startup","The failure is confined to a developer laptop running sample files."),
("database","critical","payments","PostgreSQL rejects new sessions","Payments have stopped for the entire customer base. The backup payment path is also unavailable."),
("infrastructure","high","compute","Host CPUs pinned","Most customers experience severe delays, though transactions still complete."),
("cache","medium","profiles","Redis lookup failures","A handful of users need to refresh manually to see their updated profiles."),
("database","low","analytics","PostgreSQL deadlock","A rehearsal on a disposable test database failed. Production was untouched.")
]

def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf8")
    tmp.replace(path)

def run(out, signature, calls):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (cat, level, service, title, description) in enumerate(CASES, 1):
        print(i, "/", len(CASES), title, flush=True)
        incident = dict(service=service, title=title, description=description)
        row = dict(id=i, category=cat, expected=level)
        for key, call in calls.items():
            path = out / f"{i:02}-{key}.json"
            if not path.exists():
                start = time.perf_counter()
                result = call(dict(incident=incident.copy()))
                save(path, dict(signature=signature, result=result,
                                seconds=round(time.perf_counter()-start, 3)))
            record = json.loads(path.read_text(encoding="utf8"))
            if record["signature"] != signature:
                raise SystemExit("Configuration changed. Rename the triage_9e directory before restarting.")
            row[key] = record["result"]["suggested_severity"]
            row[key+"_category"] = record["result"]["category"]
            row[key+"_seconds"] = record["seconds"]
        row["hybrid"] = "critical" if "critical" in (row["baseline"], row["revised"]) else row["baseline"]
        rows.append(row)
    summary = dict(n=len(rows), critical_total=sum(r["expected"]=="critical" for r in rows))
    for key in ("baseline","revised","hybrid"):
        metrics = score(rows,key)
        source = "revised" if key=="hybrid" else key
        metrics["category_correct"] = sum(r["category"]==r[source+"_category"] for r in rows)
        metrics["mean_triage_seconds"] = round(sum(
            r["baseline_seconds"]+r["revised_seconds"] if key=="hybrid" else r[key+"_seconds"]
            for r in rows)/len(rows),2)
        summary[key] = metrics
    save(out/"results.json", rows)
    save(out/"summary.json", summary)
    print(json.dumps(summary, indent=2))
    return summary

def main():
    import httpx
    from app.pipeline import classify, kb, Triage
    digest = json.loads((ROOT/"evaluation/local/models.json").read_text())[kb.LLM]
    with httpx.Client(timeout=15, trust_env=False) as client:
        models = client.get("http://127.0.0.1:11434/api/tags").raise_for_status().json()["models"]
    if not any(m["name"]==kb.LLM and m["digest"]==digest for m in models):
        raise SystemExit("Check ollama list. Expected the same model as Phase 9C.")
    config = [CASES, digest, NEW, inspect.getsource(classify), inspect.getsource(trial), Triage.model_json_schema()]
    signature = hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
    run(ROOT/"evaluation/triage_9e", signature, {
        "baseline": lambda c: classify(c)["triage"],
        "revised": lambda c: trial(c,kb.LLM,Triage,kb.ollama)
    })

if __name__=="__main__":
    main()
