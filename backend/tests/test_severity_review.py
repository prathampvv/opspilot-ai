"""Phase 9F classifier contract. Ollama responses are simulated."""
import json
from unittest import TestCase
from unittest.mock import patch
from app import pipeline


class TestSeverityReview(TestCase):
    def check_review(self, reported, suggested, review):
        incident = dict(title="Payment failed", service="payment",
                        description="Checkout timed out", severity=reported)
        prediction = dict(category="application", suggested_severity=suggested,
                          rationale="Checkout requests timed out.")
        response = {"message": {"content": json.dumps(prediction)}}
        with patch.object(pipeline.kb, "ollama", return_value=response) as model:
            result = pipeline.classify({"incident": incident, "logs": "Pool full"})["triage"]
        model.assert_called_once()
        payload = model.call_args.args[1]
        self.assertNotIn("severity", json.loads(payload["messages"][1]["content"]))
        self.assertEqual(result["policy_version"], "9f")
        self.assertEqual(result["suggested_severity"], suggested)
        self.assertEqual(incident["severity"], reported)
        self.assertIs(result["severity_review_required"], review)

    def test_reported_critical_preserved(self):
        self.check_review("critical", "high", True)

    def test_suggested_critical(self):
        self.check_review("medium", "critical", True)

    def test_both_critical(self):
        self.check_review("critical", "critical", True)

    def test_noncritical_disagreement(self):
        self.check_review("high", "medium", True)

    def test_noncritical_agreement(self):
        self.check_review("medium", "medium", False)

    def test_missing_reported_value(self):
        self.check_review(None, "low", True)
