# OpsPilot — Multi-Agent AI Incident Investigation & Workflow Automation Platform

[![OpsPilot CI](https://github.com/prathampvv/opspilot-ai/actions/workflows/opspilot-ci.yml/badge.svg?branch=main)](https://github.com/prathampvv/opspilot-ai/actions/workflows/opspilot-ci.yml)
[![Live demo on Render](https://img.shields.io/badge/Live_demo-Render-17664f?logo=render&logoColor=white)](https://opspilot-prathampvv.onrender.com/)
![FastAPI](https://img.shields.io/badge/Python-FastAPI-00796b?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/AI-LangGraph-253746)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-336791?logo=postgresql&logoColor=white)

**Developed by [Pratham Verma](https://github.com/prathampvv)**

OpsPilot helps an on-call engineer investigate service incidents. It searches operational runbooks, checks quoted evidence, and records what still needs investigation. A reviewer can authorize a simulated diagnostic. **No live remediation runs.**

**[Open the live demo](https://opspilot-prathampvv.onrender.com/)** · [Architecture](#architecture) · [Local setup](#local-setup) · [Evaluation](#evaluation) · [CI workflow](.github/workflows/opspilot-ci.yml) · [Dark theme](docs/images/dark.png)

## Try a live investigation

Choose **Checkout payments failing**, **Sessions expire during login** or **Archive writes failing**, then click **Run investigation**. Expand **Triage** to see the severity rationale and **Retrieved runbooks** to compare the supporting evidence. The first request can take a minute while the API wakes up.

The public demo uses synthetic incidents and live Gemini inference. Reports are marked **Fresh** or **Cached**. The API can reuse a report for 15 minutes. New investigations share a 30-second cooldown and a limit of 12 attempts per rolling 24 hours per server process. A restart resets these limits.

![OpsPilot incident desk showing an incident queue and Redis investigation](docs/images/light.png)

*Local demo with sample incidents. The detail pane keeps the cited runbook and next check beside the queue.*

## A checkout outage

A payment service returns HTTP 503. Its logs show connection timeouts and 100 active connections out of 100. OpsPilot retrieves the PostgreSQL pool runbook and records saturation. A full pool alone cannot distinguish a traffic spike from slow queries or a connection leak. The next check compares waiting clients and transaction age against request volume.

In a local run, the model suggested **high** for an incident reported as **critical**. OpsPilot preserved the reported severity and flagged the discrepancy. The model also labeled the symptom as an application issue while retrieval surfaced database evidence. Triage sees the incident text. Diagnosis also receives logs.

## Architecture

### Public demo

The [React incident desk](frontend/demo/) runs on a Render Static Site. The [FastAPI demo](backend/app/public_demo.py) accepts only predefined scenarios. It returns the report to the browser without writing incident history or exposing approval and automation endpoints.

```mermaid
flowchart TD
    UI[React on Render] --> API[FastAPI on Render]
    API -->|Cached report| UI
    API -->|Fresh investigation| G[LangGraph]
    G --> T[Gemini triage]
    T --> E[Gemini Embedding 2]
    E -->|768 dimensions| DB[Neon PostgreSQL with pgvector]
    DB -->|Top three runbooks| D[Gemini diagnosis]
    D --> V[Citation and severity checks]
    V --> API
```

The cloud graph uses Gemini 3.1 Flash-Lite. The evaluation below measures the local Ollama model. The [health endpoint](https://opspilot-api-prathampvv.onrender.com/health) checks the API process. Run an investigation to exercise retrieval and generation.

### Full local workspace

```mermaid
flowchart TD
  UI[React incident desk] --> API[FastAPI]
  API -->|Queue job| Q[Redis]
  Q --> W[Python worker]
  W --> G[LangGraph investigation]
  API -->|Synchronous request| G
  G --> T[Ollama triage]
  T --> R[Runbook retrieval and diagnosis]
  R <-->|Vector search| DB[PostgreSQL and pgvector]
  R --> D{Evidence checks}
  D -->|Supported| A[Assess signals]
  D -->|Insufficient| H[Flag uncertainty]
  A --> S[Save report]
  H --> S
  S --> DB
  API --> P[Approval policy]
  P --> DB
  N[n8n] -->|Request simulation and verify audit| API
  M[Prometheus] -->|Scrape metrics| API
  F[Grafana] --> M
```

PostgreSQL stores incidents, jobs, investigations and approval events. Redis queues work so the API can return a job ID before local inference finishes. The worker and synchronous endpoint share the investigation graph.

**Two separate review mechanisms**

- The report flags severity disagreements, missing or invalid reported severity, and critical suggestions. The flag is informational. It does not issue an approval.
- The API permits a pool diagnostic request only for an untruncated report with observed saturation, 100% utilization and a matched DB-01 citation. A reviewer approves or rejects it. Only an operator can record the approved simulation. Expired requests and invalid transitions are blocked.

## n8n automation workflow

A reviewer approves a diagnostic request before n8n runs. The [workflow](workflow/OpsPilot.json) validates the approval ID, checks that the approval is still valid, and asks FastAPI to record a simulation. It then reads the audit trail and returns **Confirmed** only after verifying the recorded event.

[![Successful n8n execution from Approval webhook through Simulate and Read audit trail to Confirmed, with branches for invalid or blocked requests and audit checks](docs/images/n8n-execution.webp)](docs/images/n8n-execution.webp)

*This local workflow completed in 931 ms. That time excludes the AI investigation and human review. The public demo does not run this workflow.*

## Local setup

Tested locally on Windows with PowerShell, Python 3.12, Node.js 22, Docker Desktop and Ollama. Run commands from the repository root unless indicated. Use synthetic data and keep the demo on localhost.

### 1. Prepare the backend and models

Start Docker Desktop and Ollama. On a fresh checkout, configure the local database password before starting Compose. Keep the generated .env private and retain it when reusing an existing database volume.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
python configure.py
docker compose -p opspilot up -d --wait db redis
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

### 2. Start the API

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.knowledge
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The indexing command embeds the [runbooks](backend/app/runbooks.json). Repeat it after editing them. Open [API docs](http://127.0.0.1:8000/docs) or check [database readiness](http://127.0.0.1:8000/ready).

### 3. Start the worker and browser console

In a second terminal from the repository root, run the worker.

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.worker
```

In a third terminal from the root, start the frontend.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the [incident desk](http://127.0.0.1:5173). Create a synthetic incident and submit an investigation. Leave the worker running for queued jobs.

### 4. Try a synchronous investigation

This example stores a new incident and report. It needs the API, indexed database and Ollama. It bypasses the queue.

```powershell
$api = 'http://127.0.0.1:8000'
$body = @{
    title = 'Checkout returns HTTP 503'
    service = 'payment-service'
    description = 'All customers blocked. PostgreSQL connection timeouts. No workaround.'
    severity = 'critical'
} | ConvertTo-Json
$incident = Invoke-RestMethod -Uri "$api/incidents" -Method Post -ContentType 'application/json' -Body $body
$logs = @{logs = "Database connection timeout. PaymentService connection pool exhausted.`nActive connections 100/100`nCheckout HTTP 503"} | ConvertTo-Json
$result = Invoke-RestMethod -Uri "$api/incidents/$($incident.id)/investigations" -Method Post -ContentType 'application/json' -Body $logs -TimeoutSec 600
$result.report | ConvertTo-Json -Depth 10
```

| API route | Purpose |
| --- | --- |
| POST /incidents/{id}/jobs | Queue an investigation |
| GET /jobs/{job_id} | Read job state and completed report |
| GET /incidents/{id}/investigations | Review stored reports |
| GET /runbooks/search | Search runbooks |
| POST /investigations/{id}/approval | Request an eligible simulation |
| POST /approvals/{id}/events | Submit an authorized transition |
| GET /approvals/{id} | Inspect the audit trail |

### Optional automation and monitoring

For approvals, add distinct random OPS_OPERATOR_KEY and OPS_REVIEWER_KEY values of at least 32 characters to the root .env before starting FastAPI. Generate each separately with `python -c "import secrets; print(secrets.token_hex(32))"`. Use a third independent secret for the webhook. Never commit these values.

Run `docker compose -p opspilot up -d n8n`, open [n8n](http://localhost:5678) and import [the workflow](workflow/OpsPilot.json). Configure Header Auth with X-Webhook-Key for the incoming webhook and X-Ops-Key with the operator key for API requests. Keep the reviewer key outside n8n. After a reviewer approves an eligible request, listen for a test event and POST a JSON object containing approval_id to the test URL with the webhook header. The workflow checks status and reads back the audit trail.

For [Prometheus](http://localhost:9090) and [Grafana](http://localhost:3100), run the following from the root. The first command creates a local Grafana password file only if missing. Use admin and the value in that private file on first sign-in.

```powershell
python -c "from pathlib import Path; import secrets; p=Path('monitoring/grafana/.env'); p.exists() or p.open('x').write(secrets.token_hex(32))"
docker compose -p opsmonitor -f monitoring/compose.yaml -f monitoring/grafana.compose.yaml up -d
```

Check the [metrics endpoint](http://127.0.0.1:8000/metrics) and Prometheus target health. Containers need access to the API at host.docker.internal on port 8000. Dependency reachability does not establish that a worker is consuming jobs.

## Evaluation

Historical local runs with Llama 3.2 3B on synthetic cases. Category and severity are exact matches against expected labels. Critical recall counts detected critical cases. The two sets have different input distributions.

| Cases | Approach | Category | Severity | Critical recall | Mean triage time |
| --- | --- | ---: | ---: | ---: | ---: |
| 50, five impact descriptions | Original | 8/50 | 34/50 | 6/10 | — |
| 50, five impact descriptions | Revised | 43/50 | 27/50 | 10/10 | — |
| 50, five impact descriptions | Hybrid | 43/50 | 38/50 | 10/10 | — |
| 12 fresh descriptions | Original | 6/12 | 6/12 | 0/3 | 27.95 s |
| 12 fresh descriptions | Revised | 12/12 | 5/12 | 2/3 | 21.70 s |
| 12 fresh descriptions | Hybrid | 12/12 | 8/12 | 2/3 | 49.65 s |

The hybrid used revised categories and the original severity unless either call predicted critical. Its time sums both calls. The single revised call matched hybrid critical recall on the small fresh set and took less time. It missed one critical case and got seven severity labels wrong. Severity remains advisory. These numbers measure triage, not full investigation latency or production performance.

To evaluate the current graph with a fresh output directory, run this from the root after indexing.

```powershell
.\.venv\Scripts\python.exe .\evaluate_phase9c.py --limit 55 --run current_9f
```

This includes five out-of-scope controls. The scripts compare_phase9d.py, compare_phase9d2.py and validate_phase9e.py rely on earlier artifacts or the installed classifier. The current classifier already includes the revised prompt. Rerunning those scripts on this checkout cannot reconstruct the historical baseline. The optional benchmark_phase3.py explores additional local models.

## Tests and CI

From the root with the migrated test database available, run each check separately.

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -v
Set-Location ..\frontend
npm run build
```

GitHub Actions is configured to run backend tests against an ephemeral pgvector database and build the frontend. Mocked classifier tests verify the review policy without calling a live model. Live inference, n8n and dashboard checks are separate local exercises.

## About the author

I'm Pratham Verma, a 2025 Computer Science and Engineering graduate from VIT Vellore specialising in Information Security.

I built OpsPilot to explore a question I had about incident response. When a service goes down, how much of the investigation can AI handle before an engineer needs to step in? In one test, the model suggested lowering a critical payment incident to high. That's why OpsPilot keeps the reported severity, flags disagreements for review and requires human approval before simulating a diagnostic.

[![GitHub profile](https://img.shields.io/badge/GitHub-prathampvv-24292F?logo=github&logoColor=white)](https://github.com/prathampvv)
[![LinkedIn profile](https://img.shields.io/badge/LinkedIn-Pratham%20Verma-0A66C2)](https://www.linkedin.com/in/prathampvv/)
[![Email Pratham](https://img.shields.io/badge/Email-prathampv110%40gmail.com-B3261E?logo=gmail&logoColor=white)](mailto:prathampv110@gmail.com)
