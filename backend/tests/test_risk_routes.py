import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.risk_routes import router


class RiskRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def test_complete_inputs_return_scored_assessment(self):
        response = self.client.get(
            "/api/v1/risk/assess",
            params={
                "premium": 100,
                "delta": 0.5,
                "theta_per_hour": 2,
                "spread": 2,
                "round_trip_cost": 0.5,
                "holding_minutes": 30,
                "spot": 22000,
                "iv_pct": 15,
            },
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "OK")
        self.assertAlmostEqual(body["required_move_points"], 5.0)
        self.assertIsNotNone(body["score"])

    def test_missing_inputs_are_reported_not_zeroed(self):
        response = self.client.get("/api/v1/risk/assess", params={"premium": 100})
        body = response.json()
        self.assertEqual(body["status"], "INSUFFICIENT DATA")
        self.assertIsNone(body["score"])
        self.assertIn("option delta (0 < |delta| <= 1)", body["missing"])

    def test_iv_percentile_outside_range_is_rejected(self):
        response = self.client.get("/api/v1/risk/assess", params={"iv_percentile": 150})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
