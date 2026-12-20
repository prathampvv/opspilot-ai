def route(state):
    rag = state["rag"]
    if rag.get("citation_status") != "matched" or not rag.get("citation"):
        return "review"
    return "assess"

def review(state):
    return {"decision":{"status":"needs_review","next_check":"Inspect the logs and runbooks manually before drawing conclusions."}}

def assess(state):
    rag = state["rag"]
    code = rag["citation"]["code"]
    if code == "DB-01":
        if not any(x >= 100 for x in rag["pool_utilization_percent"]):
            return review(state)
        return {"decision":{"status":"saturation_observed",
                "uncertainty":"The sample shows saturation. Traffic, slow queries and leaks remain possible.",
                "next_check":"Compare waiting clients and transaction age with request volume at the incident time."}}
    return {"decision":{"status":"hypothesis_only",
            "next_check":"Compare the cited symptoms with independent service metrics."}}
