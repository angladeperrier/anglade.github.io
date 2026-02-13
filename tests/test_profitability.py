import json
import tempfile
import unittest
from pathlib import Path

from centris_agent.agent import CommercialProfitabilityAgent


class ProfitabilityTest(unittest.TestCase):
    def test_profitability_metrics(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Path(tmpdir) / "config.json"
            config.write_text(
                json.dumps(
                    {
                        "centris": {"search_urls": []},
                        "agent": {"polling_interval_minutes": 60, "output_dir": "outputs"},
                        "assumptions": {
                            "default_area_sqft": 1000,
                            "annual_rent_per_sqft": 30,
                            "vacancy_rate": 0.05,
                            "operating_expense_ratio": 0.30,
                            "down_payment_ratio": 0.25,
                            "interest_rate": 0.06,
                            "amortization_years": 25,
                        },
                        "thresholds": {"min_cap_rate": 0.06, "min_cash_on_cash": 0.08},
                    }
                ),
                encoding="utf-8",
            )

            agent = CommercialProfitabilityAgent(config)
            result = agent._analyze_profitability(asking_price=350000, area_sqft=1200)

            self.assertEqual(result["gross_income_estimate"], 36000)
            self.assertEqual(result["noi_estimate"], 23400)
            self.assertEqual(result["cap_rate_estimate"], 0.0669)


if __name__ == "__main__":
    unittest.main()
