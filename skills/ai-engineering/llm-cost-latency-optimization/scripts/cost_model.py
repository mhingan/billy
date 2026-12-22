#!/usr/bin/env python3
"""Compute LLM request costs from user-supplied prices and token counts.

No prices are built in: every price comes from the PRICES file you provide.
Read-only, deterministic, stdlib only; never calls a network or an LLM.

Usage:
  python3 cost_model.py PRICES.json REQUESTS.(json|csv)
         [--baseline SCENARIO] [--summary-only] [--project N]
         [--input-excludes-cached]

PRICES.json:
  {"currency": "USD", "unit_tokens": 1000000,
   "models": {"model-a": {"input": 1.0, "output": 2.0,
                          "cached_input": 0.1, "cache_write": 1.25}}}
  Prices are per `unit_tokens` tokens (default 1,000,000). `cached_input`
  and `cache_write` are required only if requests use those token kinds.

REQUESTS: JSON list of objects (or {"requests": [...]}) or CSV with header.
  Required fields: model, input_tokens, output_tokens
  Optional: id, scenario (default "default"), cached_input_tokens,
            cache_write_tokens, count (multiplier, default 1)
  By default input_tokens is the TOTAL prompt size and cached/cache-write
  tokens are a subset of it. Pass --input-excludes-cached when your
  provider reports them separately (check your provider's usage fields).

Scenarios are compared against --baseline (default: first scenario seen).
--project N prints the cost of N requests at each scenario's mean cost.
Exit codes: 0 ok, 1 invalid rows (reported), 2 usage or unreadable input.
"""
import argparse
import csv
import io
import json
import sys

INT_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_tokens", "count")


class InputError(ValueError):
    pass


def load_prices(data):
    """Validate a prices mapping; return (models, unit_tokens, currency)."""
    if not isinstance(data, dict) or not isinstance(data.get("models"), dict) or not data["models"]:
        raise InputError("prices file needs a non-empty 'models' object")
    unit = data.get("unit_tokens", 1000000)
    if not isinstance(unit, (int, float)) or unit <= 0:
        raise InputError("unit_tokens must be a positive number")
    models = {}
    for name, p in data["models"].items():
        if not isinstance(p, dict):
            raise InputError(f"model {name!r}: price entry must be an object")
        clean = {}
        for key in ("input", "output", "cached_input", "cache_write"):
            if key in p:
                v = p[key]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                    raise InputError(f"model {name!r}: {key} must be a non-negative number")
                clean[key] = float(v)
        for key in ("input", "output"):
            if key not in clean:
                raise InputError(f"model {name!r}: missing required price {key!r}")
        models[name] = clean
    return models, float(unit), str(data.get("currency", ""))


def _to_int(value, field):
    if value is None or value == "":
        return 0 if field != "count" else 1
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise InputError(f"{field} is not a number: {value!r}") from None
    if f < 0 or f != int(f):
        raise InputError(f"{field} must be a non-negative integer: {value!r}")
    return int(f)


def normalise_request(raw, index):
    """Return a request dict with typed fields; raise InputError on bad input."""
    if not isinstance(raw, dict):
        raise InputError("row is not an object")
    for field in ("model", "input_tokens", "output_tokens"):
        if raw.get(field) in (None, ""):
            raise InputError(f"missing {field}")
    req = {
        "id": str(raw.get("id") or f"row{index + 1}"),
        "scenario": str(raw.get("scenario") or "default"),
        "model": str(raw["model"]),
    }
    for field in INT_FIELDS:
        req[field] = _to_int(raw.get(field), field)
    return req


def parse_requests(text, fmt):
    """Parse request rows from JSON or CSV text into raw dicts."""
    if fmt == "json":
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("requests")
        if not isinstance(data, list):
            raise InputError("requests JSON must be a list or {'requests': [...]} ")
        return data
    reader = csv.DictReader(io.StringIO(text))
    return [{k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k} for row in reader]


def request_cost(req, models, unit, input_excludes_cached=False):
    """Return cost breakdown for one request (already multiplied by count)."""
    if req["model"] not in models:
        raise InputError(f"no price for model {req['model']!r}")
    p = models[req["model"]]
    cached, write = req["cached_input_tokens"], req["cache_write_tokens"]
    if cached and "cached_input" not in p:
        raise InputError(f"model {req['model']!r} has cached tokens but no cached_input price")
    if write and "cache_write" not in p:
        raise InputError(f"model {req['model']!r} has cache-write tokens but no cache_write price")
    if input_excludes_cached:
        uncached = req["input_tokens"]
    else:
        uncached = req["input_tokens"] - cached - write
        if uncached < 0:
            raise InputError("cached + cache_write tokens exceed input_tokens "
                             "(use --input-excludes-cached if reported separately)")
    n = req["count"]
    parts = {
        "input": uncached * p["input"] / unit,
        "cached_input": cached * p.get("cached_input", 0.0) / unit,
        "cache_write": write * p.get("cache_write", 0.0) / unit,
        "output": req["output_tokens"] * p["output"] / unit,
    }
    parts = {k: v * n for k, v in parts.items()}
    parts["total"] = sum(parts.values())
    return parts


def summarize(requests, costs):
    """Aggregate per scenario, preserving first-seen order."""
    out = {}
    for req, cost in zip(requests, costs):
        s = out.setdefault(req["scenario"], {"requests": 0, "input_tokens": 0, "output_tokens": 0,
                                              "cached_input_tokens": 0, "cost": 0.0})
        n = req["count"]
        s["requests"] += n
        s["input_tokens"] += req["input_tokens"] * n
        s["output_tokens"] += req["output_tokens"] * n
        s["cached_input_tokens"] += req["cached_input_tokens"] * n
        s["cost"] += cost["total"]
    for s in out.values():
        s["cost_per_request"] = s["cost"] / s["requests"] if s["requests"] else 0.0
    return out


def compare(summary, baseline):
    """Return {scenario: (delta_per_request, pct_per_request or None)} vs baseline."""
    if baseline not in summary:
        raise InputError(f"baseline scenario {baseline!r} not found")
    base = summary[baseline]["cost_per_request"]
    result = {}
    for name, s in summary.items():
        delta = s["cost_per_request"] - base
        result[name] = (delta, (delta / base * 100.0) if base else None)
    return result


def run(prices_data, raw_rows, baseline=None, input_excludes_cached=False):
    """Pure entry point: returns (requests, costs, summary, comparison, errors)."""
    models, unit, _currency = load_prices(prices_data)
    requests, costs, errors = [], [], []
    for i, raw in enumerate(raw_rows):
        try:
            req = normalise_request(raw, i)
            cost = request_cost(req, models, unit, input_excludes_cached)
        except InputError as exc:
            errors.append(f"row {i + 1}: {exc}")
            continue
        requests.append(req)
        costs.append(cost)
    summary = summarize(requests, costs)
    comparison = {}
    if summary:
        comparison = compare(summary, baseline or next(iter(summary)))
    return requests, costs, summary, comparison, errors


def _fmt(v):
    return f"{v:.6f}"


def main(argv):
    ap = argparse.ArgumentParser(description="LLM cost model from user-supplied prices.")
    ap.add_argument("prices")
    ap.add_argument("requests")
    ap.add_argument("--baseline")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--project", type=int, default=0)
    ap.add_argument("--input-excludes-cached", action="store_true")
    if not argv:
        print(__doc__.strip())
        return 2
    args = ap.parse_args(argv)
    try:
        with open(args.prices, encoding="utf-8") as fh:
            prices_data = json.load(fh)
        with open(args.requests, encoding="utf-8") as fh:
            text = fh.read()
        fmt = "csv" if args.requests.lower().endswith(".csv") else "json"
        rows = parse_requests(text, fmt)
        _, _, currency = load_prices(prices_data)
        requests, costs, summary, comparison, errors = run(
            prices_data, rows, args.baseline, args.input_excludes_cached)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}")
        return 2
    cur = f" {currency}" if currency else ""
    if not args.summary_only:
        print("scenario,id,model,count,input_cost,cached_input_cost,cache_write_cost,output_cost,total_cost")
        for req, c in zip(requests, costs):
            print(",".join([req["scenario"], req["id"], req["model"], str(req["count"]),
                            _fmt(c["input"]), _fmt(c["cached_input"]), _fmt(c["cache_write"]),
                            _fmt(c["output"]), _fmt(c["total"])]))
        print()
    base = args.baseline or (next(iter(summary)) if summary else "")
    print(f"Scenario summary (currency{cur or ' unspecified'}; baseline: {base})")
    for name, s in summary.items():
        delta, pct = comparison[name]
        pct_s = "n/a" if pct is None else f"{pct:+.1f}%"
        line = (f"  {name}: requests={s['requests']} in={s['input_tokens']} cached={s['cached_input_tokens']} "
                f"out={s['output_tokens']} total={_fmt(s['cost'])} per_request={_fmt(s['cost_per_request'])} "
                f"vs_baseline={delta:+.6f} ({pct_s})")
        if args.project > 0:
            line += f" projected_{args.project}={_fmt(s['cost_per_request'] * args.project)}"
        print(line)
    for err in errors:
        print(f"invalid: {err}")
    print("Costs reflect only the prices supplied; verify them against your current contract.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
