ACTION="simulate_pool_diagnostics_v1"

def eligible(report):
    rag=report.get("rag",{})
    return (report.get("decision",{}).get("status")=="saturation_observed"
            and rag.get("citation_status")=="matched"
            and (rag.get("citation") or {}).get("code")=="DB-01"
            and not report.get("input_truncated",True)
            and 100 in rag.get("pool_utilization_percent",[]))

def transition(status,event,role,expired=False):
    if expired:
        return None
    return {("pending","approve","reviewer"):"approved",
            ("pending","reject","reviewer"):"rejected",
            ("approved","simulate","operator"):"simulated"}.get((status,event,role))
