from app.pipeline import build

def test_branches():
    for matched in (True,False):
        def fake(state):
            return {"rag":{"citation_status":"matched" if matched else "abstained",
                           "citation":{"code":"DB-01"} if matched else None,
                           "pool_utilization_percent":[100]}}
        graph=build(lambda state:{"triage":{"category":"database"}},fake)
        output=graph.invoke({"incident":{},"logs":"test"})
        assert output["decision"]["status"]==("saturation_observed" if matched else "needs_review")
