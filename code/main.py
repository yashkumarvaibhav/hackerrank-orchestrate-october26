"""Run from any directory: python3 /path/to/repo/code/main.py."""
from __future__ import annotations
from typing import TYPE_CHECKING

from pathlib import Path
import argparse
import json
import time
import csv
from collections import Counter
from audit.config import Config
from audit.cli import add_live_arguments, live_config, build_engine
from dataclasses import replace
from audit.engine import AuditEngine
from audit.models import Decision
from audit.serializer import write_output
from audit.investigation import execution_counts, degraded_cases

if TYPE_CHECKING:
    from audit.config import Config
    from audit.engine import AuditEngine
    from audit.models import Row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attribution", choices=["strict", "relaxed"], default="relaxed")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dataset", type=Path, help="Participant dataset path for portable testing")
    parser.add_argument("--no-workflow-attribution", action="store_true", help="Disable temporal ownership inference for an ablation")
    parser.add_argument("--rerun-degraded", action="store_true", help="Recover only unavailable cases, retaining all other rows/diagnostics")
    add_live_arguments(parser)
    args = parser.parse_args()
    config = replace(live_config(args,"full"), attribution=args.attribution, workflow_attribution=not args.no_workflow_attribution)
    if args.rerun_degraded and not config.live:
        raise SystemExit("Recovery requires the live/cache agent, not a deterministic ablation")
    if args.dataset:
        raise SystemExit("Use the repository dataset/; alternate fixtures are tested through module APIs.")
    start = time.monotonic()
    try:
        engine = build_engine(config)
        config = engine.config
    except Exception:
        if config.live:
            from audit.providers import ProviderClient
            ProviderClient(config).write_report(usage_report_path(config))
        raise
    cases = engine.inputs["deletion_requests"]
    destination = args.output or config.root / "output.csv"
    if args.rerun_degraded:
        decisions = load_previous(config, destination, cases)
        recovery = []
        for pass_no in range(1, 6):
            pending = {item['case_id'] for item in degraded_cases(decisions)}
            if not pending:
                break
            selected = [case for case in cases if case['case_id'] in pending]
            print(json.dumps({'recovery_pass':pass_no, 'selected_cases':len(selected)}), flush=True)
            try:
                recovered = {d.case_id:d for d in engine.run(selected)}
            finally:
                engine.llm.client.write_report(usage_report_path(config))
            decisions = [recovered.get(d.case_id,d) for d in decisions]
            recovery.append({'pass':pass_no,'case_ids':[c['case_id'] for c in selected],
                             'remaining_degraded':len(degraded_cases(decisions))})
            persist_run(engine, decisions, cases, destination, time.monotonic()-start, recovery)
            if not degraded_cases(decisions):
                break
            engine = build_engine(config)
        if degraded_cases(decisions):
            raise SystemExit('Recovery retry budget exhausted; output and remaining degraded cases are saved')
        return
    try:
        decisions = engine.run(cases)
    finally:
        if config.live:
            engine.llm.client.write_report(usage_report_path(config))
    persist_run(engine, decisions, cases, destination, time.monotonic()-start)


def usage_report_path(config: Config) -> Path:
    """The curated usage report is rewritten by live and explicit cache runs; a keyless replay
    of the shipped snapshot reports into its run directory so it cannot overwrite it."""
    if config.execution_mode == 'auto' and config.cache_only:
        return config.cache_dir / 'runs' / config.run_id / 'usage_report.md'
    return config.root / 'code' / 'evaluation' / 'usage_report.md'


def load_previous(config: Config, destination: Path, cases: list[Row]) -> list[Decision]:
    """Reject partial/mismatched checkpoints before any prediction is replaced."""
    folder=config.root/'code/evaluation'
    previous=json.loads((folder/'full_run.json').read_text())
    if previous['usage'].get('run_id') != config.run_id or previous['attribution_mode'] != config.attribution:
        raise ValueError('Recovery requires the same logical run ID and attribution mode')
    diagnostics=json.loads((folder/'full_run_diagnostics.json').read_text())
    with destination.open(newline='') as stream:
        rows=list(csv.DictReader(stream))
    ids={case['case_id'] for case in cases}
    if len(rows)!=len(cases) or {r['case_id'] for r in rows}!=ids or set(diagnostics)!=ids:
        raise ValueError('Recovery requires a complete matching output and diagnostics checkpoint')
    return [Decision(r['case_id'],r['deletion_status'],json.loads(r['steps_json']),diagnostics[r['case_id']]) for r in rows]


def persist_run(engine: AuditEngine, decisions: list[Decision], cases: list[Row], destination: Path,
                seconds: float, recovery: list[dict] | None = None) -> None:
    config = engine.config
    write_output(destination, decisions, cases, engine.citation_times)
    summary = {"requests": len(cases), "statuses": dict(Counter(d.deletion_status for d in decisions)),
        "uncertain_cases": sum(d.diagnostics["needs_investigation"] for d in decisions),
        "cases_with_diagnostics": sum(bool(d.diagnostics["uncertainty"]) for d in decisions),
        "investigation_reason_counts": dict(Counter(reason for d in decisions for reason in d.diagnostics.get("investigation_reasons", []))),
        "workflow_new_resources": sum(len(d.diagnostics.get("workflow_new_resources", [])) for d in decisions),
        "workflow_ambiguous_cases": sum(bool(d.diagnostics.get("workflow_ambiguous")) for d in decisions),
        "incomplete_without_findings": sum(d.deletion_status == "INCOMPLETE" and not any(s["phase"] == "FINDING" for s in d.steps) for d in decisions),
        "no_verification_cases": sum(d.diagnostics.get("status_basis") == "no_observed_violation_no_verification" for d in decisions),
        "attribution_mode": config.attribution, "seconds": round(seconds, 3),
        "usage": engine.llm.stats, "extraction_errors": engine.index.extraction_errors,
        "live": config.live, "execution_mode": config.execution_mode, "runtime_fallback":config.runtime_fallback,
        "semantic_validation": engine.index.semantic_diagnostics, "context_facts":engine.index.context_facts, "new_ownership_sources":engine.index.new_ownership_sources,
        "intent_disagreements": len(engine.llm.intent_diagnostics) if config.live else 0,
        "intent_comparison": engine.llm.intent_summary if config.live else {}}
    summary["investigation_execution"] = execution_counts(decisions)
    summary["degraded_cases"] = degraded_cases(decisions)
    if recovery is not None:
        summary["recovery"] = recovery
    report_dir = config.root / "code" / "evaluation"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / 'degraded_cases.json').write_text(json.dumps(summary['degraded_cases'], indent=2) + '\n')
    (report_dir / "full_run.json").write_text(json.dumps(summary, indent=2) + "\n")
    (report_dir / f"full_run_{config.attribution}.json").write_text(json.dumps(summary, indent=2) + "\n")
    (report_dir / "full_run_diagnostics.json").write_text(json.dumps({d.case_id: d.diagnostics for d in decisions}, indent=2) + "\n")
    if config.live:
        engine.llm.client.write_report(usage_report_path(config))
    else:
        (report_dir / "usage_report.md").write_text(
            "# Full-dataset usage report\n\n"
            f"This deterministic baseline produced `{destination.name}` for {len(cases)} evaluation requests with {config.attribution} attribution.\n\n"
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
