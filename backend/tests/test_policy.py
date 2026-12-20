from unittest import TestCase
from app.policy import eligible,transition

class TestPolicy(TestCase):
    def test_happy(self):
        self.assertEqual(transition("pending","approve","reviewer"),"approved")
        self.assertEqual(transition("approved","simulate","operator"),"simulated")
    def test_reject(self):
        self.assertEqual(transition("pending","reject","reviewer"),"rejected")
        self.assertIsNone(transition("rejected","simulate","operator"))
    def test_replay(self):
        self.assertIsNone(transition("simulated","simulate","operator"))
    def test_wrong_role(self):
        self.assertIsNone(transition("pending","approve","operator"))
    def test_skip(self):
        self.assertIsNone(transition("pending","simulate","operator"))
    def test_expired(self):
        self.assertIsNone(transition("approved","simulate","operator",True))
    def test_evidence(self):
        r=dict(decision=dict(status="saturation_observed"),input_truncated=False,
               rag=dict(citation_status="matched",citation=dict(code="DB-01"),pool_utilization_percent=[100]))
        self.assertTrue(eligible(r))
        self.assertFalse(eligible(dict(r,input_truncated=True)))
        self.assertFalse(eligible({}))
