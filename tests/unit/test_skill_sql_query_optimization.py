import copy
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/backend-api-data/sql-query-optimization/scripts/explain_summary.py"
spec = importlib.util.spec_from_file_location("explain_summary", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Shape follows PostgreSQL EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON); values are synthetic.
FIXTURE = [{
    "Plan": {
        "Node Type": "Sort", "Plan Rows": 50, "Actual Rows": 48210, "Actual Loops": 1,
        "Sort Key": ["o.created_at DESC"], "Sort Method": "external merge",
        "Sort Space Used": 23456, "Sort Space Type": "Disk",
        "Plans": [{
            "Node Type": "Nested Loop", "Parent Relationship": "Outer", "Join Type": "Inner",
            "Plan Rows": 50, "Actual Rows": 48210, "Actual Loops": 1,
            "Plans": [
                {"Node Type": "Seq Scan", "Parent Relationship": "Outer", "Relation Name": "orders",
                 "Alias": "o", "Plan Rows": 50, "Actual Rows": 48210, "Actual Loops": 1,
                 "Filter": "(status = 'open'::text)", "Rows Removed by Filter": 951790,
                 "Shared Hit Blocks": 120, "Shared Read Blocks": 9000},
                {"Node Type": "Index Scan", "Parent Relationship": "Inner",
                 "Relation Name": "customers", "Alias": "c", "Index Name": "customers_pkey",
                 "Plan Rows": 1, "Actual Rows": 1, "Actual Loops": 48210},
                {"Node Type": "Seq Scan", "Parent Relationship": "SubPlan", "Relation Name": "flags",
                 "Plan Rows": 10, "Actual Rows": 0, "Actual Loops": 0}
            ]
        }]
    },
    "Planning Time": 0.4, "Execution Time": 1234.5
}]

CLEAN = [{"Plan": {
    "Node Type": "Limit", "Plan Rows": 50, "Actual Rows": 50, "Actual Loops": 1,
    "Plans": [{"Node Type": "Index Scan", "Parent Relationship": "Outer", "Relation Name": "orders",
               "Index Name": "orders_status_created_idx", "Plan Rows": 60, "Actual Rows": 50,
               "Actual Loops": 1}]
}}]


def rules(plan, **kw):
    return {f[0] for f in mod.analyse(mod.load_plan(json.dumps(plan)), **kw)}


class ExplainSummaryTest(unittest.TestCase):
    def test_fixture_flags_all_hotspots(self):
        found = rules(FIXTURE)
        self.assertEqual(found, {"seq-scan", "row-misestimate", "sort-spill", "nested-loop-loops"})

    def test_never_executed_node_ignored(self):
        findings = mod.analyse(mod.load_plan(json.dumps(FIXTURE)))
        self.assertFalse(any("flags" in f[2] for f in findings))

    def test_misestimate_ratio_and_direction(self):
        findings = [f for f in mod.analyse(mod.load_plan(json.dumps(FIXTURE)))
                    if f[0] == "row-misestimate"]
        self.assertTrue(all("underestimate" in f[3] for f in findings))
        self.assertTrue(any("964x" in f[3] for f in findings))

    def test_clean_plan_has_no_findings(self):
        self.assertEqual(rules(CLEAN), set())

    def test_thresholds_are_configurable(self):
        self.assertNotIn("nested-loop-loops", rules(FIXTURE, loops=100000))
        self.assertNotIn("seq-scan", rules(FIXTURE, seq_rows=10 ** 7))

    def test_hash_spill(self):
        plan = {"Node Type": "Hash", "Plan Rows": 10, "Actual Rows": 10, "Actual Loops": 1,
                "Hash Batches": 8, "Original Hash Batches": 1}
        self.assertEqual(rules(plan), {"hash-spill"})

    def test_estimate_only_plan(self):
        plan = copy.deepcopy(FIXTURE)
        def strip(node):
            for k in ("Actual Rows", "Actual Loops", "Rows Removed by Filter"):
                node.pop(k, None)
            for c in node.get("Plans", []):
                strip(c)
        strip(plan[0]["Plan"])
        self.assertEqual(rules(plan, seq_rows=40), {"seq-scan", "sort-spill"})

    def test_psql_wrapped_output_and_cli(self):
        body = json.dumps(FIXTURE, indent=2).splitlines()
        text = "              QUERY PLAN\n--------------------------------------\n"
        text += "\n".join(f" {ln}+" for ln in body) + "\n(1 row)\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "plan.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = mod.main([path])
        self.assertEqual(code, 1)
        self.assertIn("[sort-spill]", buf.getvalue())

    def test_unreadable_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("not a plan")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(mod.main([path]), 2)


if __name__ == "__main__":
    unittest.main()
