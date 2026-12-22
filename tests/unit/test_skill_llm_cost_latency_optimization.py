import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/ai-engineering/llm-cost-latency-optimization"
SCRIPT = SKILL / "scripts/cost_model.py"
spec = importlib.util.spec_from_file_location("cost_model", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PRICES = {"currency": "XTS", "unit_tokens": 1000000, "models": {
    "big": {"input": 10.0, "output": 20.0, "cached_input": 1.0, "cache_write": 12.0},
    "small": {"input": 1.0, "output": 2.0},
}}


class CostModelTest(unittest.TestCase):
    def test_basic_cost_from_supplied_prices(self):
        reqs, costs, summary, _, errors = mod.run(PRICES, [
            {"model": "big", "input_tokens": 1000000, "output_tokens": 500000}])
        self.assertEqual(errors, [])
        self.assertAlmostEqual(costs[0]["total"], 10.0 + 10.0)
        self.assertAlmostEqual(summary["default"]["cost_per_request"], 20.0)

    def test_cached_tokens_subset_of_input_by_default(self):
        _, costs, _, _, _ = mod.run(PRICES, [{"model": "big", "input_tokens": 1000000,
                                             "cached_input_tokens": 800000, "output_tokens": 0}])
        self.assertAlmostEqual(costs[0]["input"], 2.0)
        self.assertAlmostEqual(costs[0]["cached_input"], 0.8)

    def test_input_excludes_cached_flag(self):
        _, costs, _, _, _ = mod.run(PRICES, [{"model": "big", "input_tokens": 200000,
                                             "cached_input_tokens": 800000, "output_tokens": 0}],
                                    input_excludes_cached=True)
        self.assertAlmostEqual(costs[0]["total"], 2.0 + 0.8)

    def test_count_multiplier_and_scenario_comparison(self):
        rows = [
            {"scenario": "a", "model": "big", "input_tokens": 1000, "output_tokens": 100, "count": 10},
            {"scenario": "b", "model": "small", "input_tokens": 1000, "output_tokens": 100, "count": 10},
        ]
        _, _, summary, comparison, _ = mod.run(PRICES, rows)
        self.assertEqual(summary["a"]["requests"], 10)
        self.assertAlmostEqual(summary["a"]["cost"], 10 * (0.01 + 0.002))
        delta, pct = comparison["b"]
        self.assertLess(delta, 0)
        self.assertAlmostEqual(pct, -90.0)
        self.assertEqual(comparison["a"], (0.0, 0.0))

    def test_errors_for_unknown_model_and_missing_cached_price(self):
        rows = [{"model": "nope", "input_tokens": 1, "output_tokens": 1},
                {"model": "small", "input_tokens": 10, "output_tokens": 1, "cached_input_tokens": 5},
                {"model": "big", "input_tokens": 10, "output_tokens": 1, "cached_input_tokens": 50},
                {"model": "big", "input_tokens": -3, "output_tokens": 1}]
        reqs, _, _, _, errors = mod.run(PRICES, rows)
        self.assertEqual(reqs, [])
        self.assertEqual(len(errors), 4)

    def test_rejects_bad_prices(self):
        with self.assertRaises(mod.InputError):
            mod.load_prices({"models": {"m": {"input": 1.0}}})
        with self.assertRaises(mod.InputError):
            mod.load_prices({"models": {}})

    def test_csv_parsing_and_cli_exit_codes(self):
        csv_text = "scenario,model,input_tokens,output_tokens,count\nx,small,1000,10,2\n"
        rows = mod.parse_requests(csv_text, "csv")
        self.assertEqual(rows[0]["model"], "small")
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "prices.json")
            r = os.path.join(tmp, "req.csv")
            bad = os.path.join(tmp, "bad.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(PRICES, fh)
            with open(r, "w", encoding="utf-8") as fh:
                fh.write(csv_text)
            with open(bad, "w", encoding="utf-8") as fh:
                json.dump([{"model": "missing", "input_tokens": 1, "output_tokens": 1}], fh)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(mod.main([p, r, "--summary-only"]), 0)
                self.assertEqual(mod.main([p, bad]), 1)
                self.assertEqual(mod.main([p, r, "--baseline", "absent"]), 2)
            self.assertIn("x: requests=2", buf.getvalue())

    def test_example_assets_are_labelled_and_run(self):
        prices = json.loads((SKILL / "assets/example-prices.illustrative.json").read_text(encoding="utf-8"))
        self.assertIn("ILLUSTRATIVE", prices["_note"])
        rows = mod.parse_requests((SKILL / "assets/example-requests.illustrative.csv").read_text(encoding="utf-8"), "csv")
        _, _, summary, _, errors = mod.run(prices, rows)
        self.assertEqual(errors, [])
        self.assertEqual(list(summary), ["baseline", "cached-prefix", "routed"])

    def test_script_has_no_network_or_subprocess(self):
        src = SCRIPT.read_text(encoding="utf-8")
        for banned in ("import subprocess", "import socket", "urllib", "eval(", "exec("):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main()
