"""Run from any directory: python3 /path/to/repo/code/main.py."""
from pathlib import Path
import argparse
import json
import time
from collections import Counter
from audit.config import Config
from audit.cli import add_live_arguments, live_config, build_engine
from dataclasses import replace
from audit.engine import AuditEngine
from audit.serializer import write_output
from audit.investigation import execution_counts, degraded_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attribution", choices=["strict", "relaxed"], default="relaxed")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dataset", type=Path, help="Participant dataset path for portable testing")
    parser.add_argument("--no-workflow-attribution", action="store_true", help="Disable temporal ownership inference for an ablation")
    add_live_arguments(parser)
    args = parser.parse_args()
    config = replace(live_config(args,"full"), attribution=args.attribution, workflow_attribution=not args.no_workflow_attribution)
    if args.dataset:
        raise SystemExit("Use the repository dataset/; alternate fixtures are tested through module APIs.")
    start = time.monotonic()
    try:
        engine = build_engine(config)
        config = engine.config
    except Exception:
        if config.live:
            from audit.providers import ProviderClient
            ProviderClient(config).write_report(config.root/'code/evaluation/usage_report.md')
        raise
    cases = engine.inputs["deletion_requests"]
    try:
        decisions = engine.run(cases)
    finally:
        if config.live:
            engine.llm.client.write_report(config.root/'code/evaluation/usage_report.md')
    destination = args.output or config.root / "output.csv"
    write_output(destination, decisions, cases, engine.citation_times)
    summary = {"requests": len(cases), "statuses": dict(Counter(d.deletion_status for d in decisions)),
        "uncertain_cases": sum(d.diagnostics["needs_investigation"] for d in decisions),
        "cases_with_diagnostics": sum(bool(d.diagnostics["uncertainty"]) for d in decisions),
        "investigation_reason_counts": dict(Counter(reason for d in decisions for reason in d.diagnostics.get("investigation_reasons", []))),
        "workflow_new_resources": sum(len(d.diagnostics.get("workflow_new_resources", [])) for d in decisions),
        "workflow_ambiguous_cases": sum(bool(d.diagnostics.get("workflow_ambiguous")) for d in decisions),
        "incomplete_without_findings": sum(d.deletion_status == "INCOMPLETE" and not any(s["phase"] == "FINDING" for s in d.steps) for d in decisions),
        "no_verification_cases": sum(d.diagnostics.get("status_basis") == "no_observed_violation_no_verification" for d in decisions),
        "attribution_mode": args.attribution, "seconds": round(time.monotonic() - start, 3),
        "usage": engine.llm.stats, "extraction_errors": engine.index.extraction_errors,
        "live": config.live, "execution_mode": config.execution_mode, "runtime_fallback":config.runtime_fallback,
        "semantic_validation": engine.index.semantic_diagnostics, "context_facts":engine.index.context_facts, "new_ownership_sources":engine.index.new_ownership_sources,
        "intent_disagreements": len(engine.llm.intent_diagnostics) if config.live else 0,
        "intent_comparison": engine.llm.intent_summary if config.live else {}}
    summary["investigation_execution"] = execution_counts(decisions)
    summary["degraded_cases"] = degraded_cases(decisions)
    report_dir = config.root / "code" / "evaluation"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / 'degraded_cases.json').write_text(json.dumps(summary['degraded_cases'], indent=2) + '\n')
    (report_dir / "full_run.json").write_text(json.dumps(summary, indent=2) + "\n")
    (report_dir / f"full_run_{args.attribution}.json").write_text(json.dumps(summary, indent=2) + "\n")
    (report_dir / "full_run_diagnostics.json").write_text(json.dumps({d.case_id: d.diagnostics for d in decisions}, indent=2) + "\n")
    if config.live:
        engine.llm.client.write_report(report_dir/'usage_report.md')
    else:
        (report_dir / "usage_report.md").write_text(
            "# Full-dataset usage report\n\n"
            f"This deterministic baseline produced `{destination.name}` for {len(cases)} evaluation requests with {args.attribution} attribution.\n\n"
            "Live inference is disabled for this deterministic run. Provider integrations are available with --live. "
            f"Model setting: `{engine.llm.stats['model']}`. No model was invoked.\n\n"
            "- Live model calls: 0.\n- Input tokens: 0; output tokens: 0.\n"
            "- Total tokens: 0; average tokens per request: 0.\n"
            "- Estimated API cost: $0 total; $0 per request.\n"
            f"- Cached/deferred stub requests: {engine.llm.stats['stub_requests']}; stub cache hits: {engine.llm.stats['cache_hits']}. These are not model calls.\n\n"
            "Local PDF/OCR extraction has no API token cost. This is the current baseline run, not a final model-assisted submission run. "
            "Use --live to generate measured provider usage and this report from the durable call ledger.\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
