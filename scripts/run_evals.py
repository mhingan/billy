#!/usr/bin/env python3
"""Evaluate Skills with deterministic checks: with-skill vs without-skill responses.

Modes
  offline (default)  list scenarios and validate them; no network, no credentials.
  --grade FILE       score recorded responses. FILE is JSON:
                     {"<skill>/<scenario>": {"without": "...", "with": "..."}}
  --live             OPT-IN. Calls the Anthropic Messages API twice per scenario (once without,
                     once with the SKILL.md as system prompt). Costs real money on your account.
                     Requires ANTHROPIC_API_KEY, --model, and --i-understand-this-costs-money.

Scoring: each scenario has `expected` and `forbidden` regex checks. score = expected matched
- forbidden matched. Regex checks are a coarse proxy for quality; read the transcripts too.
Results are written to eval-results/ (git-ignored). Nothing is fabricated: missing responses are
reported as missing.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
from skillmeta import discover_skills  # noqa: E402

API_URL = "https://api.anthropic.com/v1/messages"
RESULTS_DIR = ROOT / "eval-results"


def load_scenarios(only=None):
    out = []
    for s in discover_skills(ROOT):
        if only and s.id not in only:
            continue
        f = s.path / "evals" / "evals.json"
        if f.is_file():
            for sc in json.loads(f.read_text(encoding="utf-8"))["scenarios"]:
                out.append((s, sc))
    return out


def grade(text: str, scenario: dict) -> dict:
    hits = [c["check"] for c in scenario.get("expected", []) if re.search(c["pattern"], text, re.I | re.M)]
    bad = [c["check"] for c in scenario.get("forbidden", []) if re.search(c["pattern"], text, re.I | re.M)]
    return {"expected_met": hits, "forbidden_hit": bad,
            "score": len(hits) - len(bad), "max": len(scenario.get("expected", []))}


def compare(skill_id: str, scenario: dict, without: str | None, with_: str | None) -> dict:
    row = {"key": f"{skill_id}/{scenario['id']}"}
    for label, text in (("without", without), ("with", with_)):
        row[label] = grade(text, scenario) if text is not None else None
    if row["without"] and row["with"]:
        row["delta"] = row["with"]["score"] - row["without"]["score"]
    return row


def call_api(model: str, prompt: str, system: str | None, api_key: str, max_tokens: int) -> str:
    import urllib.request  # imported lazily: only the opt-in live mode touches the network

    body = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    req = urllib.request.Request(API_URL, data=json.dumps(body).encode(), method="POST", headers={
        "x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = json.loads(resp.read())
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def summarize(rows: list) -> None:
    for r in rows:
        w, s = r["without"], r["with"]
        fmt = lambda g: "missing" if g is None else f"{g['score']}/{g['max']}"  # noqa: E731
        print(f"{r['key']:<70} without {fmt(w):>8}  with {fmt(s):>8}  delta {r.get('delta', 'n/a')}")
    deltas = [r["delta"] for r in rows if "delta" in r]
    if deltas:
        better = sum(d > 0 for d in deltas)
        print(f"{len(deltas)} compared: improved {better}, same {sum(d == 0 for d in deltas)}, "
              f"worse {sum(d < 0 for d in deltas)}. Regex scores are a proxy; inspect transcripts.")


def write_results(rows: list, meta: dict) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = RESULTS_DIR / f"results-{stamp}.json"
    out.write_text(json.dumps({"meta": meta, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="BILLY skill evaluations")
    ap.add_argument("--skill", action="append")
    ap.add_argument("--grade", metavar="FILE")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--model", help="model id for --live (required; no default on purpose)")
    ap.add_argument("--max-tokens", type=int, default=2000)
    ap.add_argument("--i-understand-this-costs-money", dest="ack", action="store_true")
    ap.add_argument("-y", "--yes", action="store_true")
    args = ap.parse_args(argv)
    scenarios = load_scenarios(args.skill)

    if args.grade:
        responses = json.loads(Path(args.grade).read_text(encoding="utf-8"))
        rows = []
        for s, sc in scenarios:
            r = responses.get(f"{s.id}/{sc['id']}")
            if r is not None:
                rows.append(compare(s.id, sc, r.get("without"), r.get("with")))
        summarize(rows)
        print(f"results: {write_results(rows, {'mode': 'grade', 'source': args.grade})}")
        return 0

    if args.live:
        key = os.environ.get("ANTHROPIC_API_KEY")
        problems = [m for m, ok in [("set ANTHROPIC_API_KEY", key), ("pass --model", args.model),
                                    ("pass --i-understand-this-costs-money", args.ack)] if not ok]
        if problems:
            print("live mode refused: " + "; ".join(problems))
            return 2
        calls = 2 * len(scenarios)
        print(f"About to make {calls} API calls to {API_URL} with model {args.model} "
              f"(up to {args.max_tokens} output tokens each). This is billed to your account.")
        if not args.yes and (not sys.stdin.isatty() or input("Proceed? [y/N] ").strip().lower() != "y"):
            print("Aborted; no calls made.")
            return 1
        rows, transcripts = [], {}
        for s, sc in scenarios:
            skill_md = (s.path / "SKILL.md").read_text(encoding="utf-8")
            without = call_api(args.model, sc["prompt"], None, key, args.max_tokens)
            with_ = call_api(args.model, sc["prompt"], skill_md, key, args.max_tokens)
            transcripts[f"{s.id}/{sc['id']}"] = {"without": without, "with": with_}
            rows.append(compare(s.id, sc, without, with_))
        summarize(rows)
        out = write_results(rows, {"mode": "live", "model": args.model, "transcripts": transcripts})
        print(f"results and transcripts: {out}")
        return 0

    by_skill = {}
    for s, sc in scenarios:
        by_skill.setdefault(s.id, []).append(sc["id"])
    for sid, ids in sorted(by_skill.items()):
        print(f"{sid}: {len(ids)} scenario(s): {', '.join(ids)}")
    print(f"{len(scenarios)} scenario(s). Offline mode only lists them. Use --grade FILE or the opt-in --live mode.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
