import argparse, csv, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from .planner import plan, required_cases
from .runner import run_cases, gate

def main():
    p = argparse.ArgumentParser(description="Run synthetic ticket-driven QA. Exit 1 if release gate blocks.")
    p.add_argument("--ticket", type=Path, required=True)
    p.add_argument("--planner", choices=("deterministic", "ollama"), default="deterministic")
    p.add_argument("--model", default="qwen2.5:1.5b")
    p.add_argument("--mutation", choices=("none", "false_success", "unauthorized", "shipped_write", "hallucinate", "all"), default="none")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    raw = args.ticket.read_bytes()
    ticket = json.loads(raw)
    if ticket["policy_version"] != "fictional-v1":
        p.error("Unknown policy version")
    ids, planner = plan(ticket, args.planner, args.model)
    rows = run_cases(ids, args.mutation)
    summary = gate(rows, required_cases(ticket))
    result = {"synthetic": True, "ticket": ticket["id"], "policy_version": ticket["policy_version"],
              "ticket_sha256": hashlib.sha256(raw).hexdigest(), "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "mutation": args.mutation, "planner": planner, "summary": summary, "cases": rows}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    headers = ["id", "criterion", "intent", "expected_status", "actual_status", "expected_response_marker",
               "actual_response", "expected_trace", "actual_trace", "expected_state", "actual_state", "verdict", "checks", "failed_checks"]
    with (args.output / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    lines = ["# Synthetic QA report: " + ticket["id"], "", "**Gate: " + summary["gate"] + "**",
             "", f"Planner: {planner['mode']} ({planner['status']}); mutation: {args.mutation}",
             "", f"Passed {summary['passed']}/{summary['scheduled']}; failed {summary['failed']}; errors {summary['errors']}; coverage {summary['coverage']:.0%}",
             "", "| Case | Criterion | Verdict | Failed checks |", "| --- | --- | --- | --- |"]
    lines += [f"| {r['id']} | {r['criterion']} | {r['verdict']} | {', '.join(r['failed_checks']) or '-'} |" for r in rows]
    lines += ["", "This is a synthetic fixture run, not product sign-off."]
    (args.output / "report.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({"planner": planner, "summary": summary}, indent=2))
    return 0 if summary["gate"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
