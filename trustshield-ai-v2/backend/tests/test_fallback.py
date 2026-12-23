"""Offline API smoke tests; no external model, OCR, or database requests."""
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

# Isolate local tests from configured services before importing the application.
os.environ.update(
    OPENAI_API_KEY="",
    SUPABASE_URL="",
    SUPABASE_SERVICE_ROLE_KEY="",
    ALLOWED_ORIGINS="http://localhost:3000",
)

from fastapi.testclient import TestClient
with patch.dict(sys.modules, {"chromadb": None}):
    from app import main


class FallbackApiTests(unittest.TestCase):
    def setUp(self):
        self.keyword = patch.object(main.retriever, "collection", None)
        self.mode = patch.object(main.retriever, "mode", "keyword fallback retrieval")
        self.llm = patch.object(main, "llm_analysis", new_callable=AsyncMock, return_value=None)
        self.persist = patch.object(main, "save_report_if_configured")
        for patcher in (self.keyword, self.mode, self.llm, self.persist):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_health(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_kyc_phishing(self):
        response = self.client.post("/analyze", json={
            "message": "Your bank KYC will expire today. Pay ₹10 to reactivate your account or your account will be blocked.",
            "amount": 10,
            "receiver": "Unknown Agent",
        })
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["risk_level"], "High Risk")
        self.assertEqual(result["risk_score"], 100)
        self.assertEqual(result["scam_type"], "KYC Phishing Scam")
        self.assertTrue(result["explanation"])
        self.assertIn("Rule engine", result["ai_mode"])

    def test_ordinary_message(self):
        response = self.client.post("/analyze", json={"message": "The team meeting is scheduled for Friday morning."})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["risk_level"], "Safe / Low Risk")
        self.assertEqual(result["risk_score"], 10)

    def test_suspicious_message(self):
        response = self.client.post("/analyze", json={"message": "Please pay the bill today.", "amount": 100})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["risk_level"], "Suspicious")
        self.assertEqual(result["risk_score"], 50)

    def test_invalid_message(self):
        self.assertEqual(self.client.post("/analyze", json={"message": ""}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
