from unittest import TestCase
from app.decision import route, assess, review

class TestDecision(TestCase):
    def test_missing(self):
        self.assertEqual(route({"rag":{"citation_status":"abstained"}}),"review")

    def test_full(self):
        state={"rag":{"citation_status":"matched","citation":{"code":"DB-01"},"pool_utilization_percent":[100]}}
        self.assertEqual(route(state),"assess")
        self.assertEqual(assess(state)["decision"]["status"],"saturation_observed")

    def test_partial(self):
        state={"rag":{"citation":{"code":"DB-01"},"pool_utilization_percent":[70]}}
        self.assertEqual(assess(state),review(state))

    def test_other(self):
        self.assertEqual(assess({"rag":{"citation":{"code":"API-01"}}})["decision"]["status"],"hypothesis_only")
