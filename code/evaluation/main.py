from pathlib import Path
from collections import Counter
import argparse
import json
import sys
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.cli import add_live_arguments, live_config, build_engine
from audit.engine import AuditEngine
from audit.loaders import read_csv
from audit.serializer import write_output
from evaluation.scoring import evaluate
from evaluation.custom_cases import run_custom_cases
from evaluation.change_report import compare, security_audit, markdown_changes


def main():
    parser = argparse.ArgumentParser(description="Score public samples; labels never enter the engine")
    parser.add_argument("--attribution", choices=["strict", "relaxed", "both"], default="both")
    add_live_arguments(parser)
    args = parser.parse_args()
    config = live_config(args,"sample")
    engine = build_engine(config)
    config = engine.config
    cases = engine.inputs["sample_deletion_requests"]
    # Expected output is read only here, after engine initialization.
    expected = read_csv(config.dataset / "sample_output.csv")
    modes = ["strict", "relaxed"] if args.attribution == "both" else [args.attribution]
    directory = config.root / "code" / "evaluation"
    reports = {}
    status_reports, comparisons, security = {}, {}, {}
    baseline_path = directory / "baseline_before_workflow.json"
    baseline = json.loads(baseline_path.read_text()) if baseline_path.exists() else None
    status_engine = AuditEngine(replace(config, live=False, workflow_attribution=False, retained_verification_obligations=False))
    for mode in modes:
        middle = evaluate(status_engine.run(cases, mode), expected)
        status_reports[mode] = middle
        decisions = engine.run(cases, mode)
        write_output(directory / f"sample_predictions_{mode}.csv", decisions, cases, engine.citation_times)
        result = evaluate(decisions, expected)
        result["uncertain_cases"] = sum(d.diagnostics["needs_investigation"] for d in decisions)
        result["diagnostics"] = {d.case_id: d.diagnostics for d in decisions}
        reports[mode] = result
        security[mode] = security_audit(engine, middle, decisions, cases)
        if baseline and mode in baseline["modes"]:
            comparisons[mode] = compare(baseline["modes"][mode], result)
        (directory / f"metrics_{mode}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(mode, json.dumps({k: result[k] for k in ["status_accuracy", "step_accuracy", "field_accuracy", "sequence_accuracy", "unordered_step_f1", "failure_groups", "uncertain_cases"]}))
    (directory / "workflow_comparison.json").write_text(json.dumps({"comparisons": comparisons, "status_only": status_reports,
        "security_audit": security}, indent=2) + "\n")
    custom = run_custom_cases()
    lines = ["# Public-sample evaluation", "", "## Run and metric definitions", "",
        "Command: `python3 code/evaluation/main.py`. The engine uses only participant evidence and rules; public expected labels are read by the scorer alone. " +
        ("Live providers supply validated facts and semantic intent. Numeric case ordering is used." if config.live else
         "Deterministic baseline; live inference disabled. Numeric case ordering is used."), "",
        "- Status accuracy: correct deletion status / 32 cases.",
        "- Step accuracy: exact seven-field equality at each array position; denominator is the sum of max(expected length, predicted length) per case.",
        "- Field accuracy: equal fields at the same array position, divided by seven times that same step-slot denominator. Missing/extra steps are penalized.",
        "- Sequence accuracy: entire ordered step array exactly equals expected; combined exact also requires correct status.",
        "- Unordered step F1: multiset exact matching excluding step_no, retaining evidence_id; provided to distinguish discovery errors from positional shifts.", ""]
    for mode, report in reports.items():
        lines += [f"## {mode.capitalize()} attribution", "",
            f"- Status: **{report['status_accuracy']:.2%}** ({report['status_correct']}/32).",
            f"- Step accuracy: **{report['step_accuracy']:.2%}** ({report['exact_position_steps']}/{report['position_step_slots']} slots).",
            f"- Field accuracy: **{report['field_accuracy']:.2%}**.",
            f"- Sequence: **{report['sequence_accuracy']:.2%}** ({report['sequence_correct']}/32).",
            f"- Combined exact case: {report['combined_exact_accuracy']:.2%}.",
            f"- Unordered step F1: {report['unordered_step_f1']:.2%}; precision {report['unordered_step_precision']:.2%}; recall {report['unordered_step_recall']:.2%}.",
            f"- Expected steps: {report['expected_steps']}; predicted steps: {report['predicted_steps']}; uncertain cases: {report['uncertain_cases']}.", "",
            "Per-field positional accuracy: " + "; ".join(f"{k} {v:.2%}" for k, v in report["per_field_accuracy"].items()) + ".", "",
            "Failure groups overlap; counts below are affected cases, not additive error totals.", ""]
        for group, count in report["failure_groups"].items():
            examples = [d["case_id"] for d in report["case_details"] if group in d["groups"]][:8]
            lines.append(f"- {group}: **{count} cases**; examples: {', '.join(examples)}.")
        lines += ["", "Status confusion: " + "; ".join(f"{k}: {v}" for k, v in report["confusion"].items()) + ".", ""]
    if comparisons and not config.live:
        lines += markdown_changes(comparisons, status_reports, security, reports)
    lines += ["## Full-dataset investigation routing", ""]
    if baseline:
        lines += [f"Before: {baseline['full_run']['uncertain_cases']}/{baseline['full_run']['requests']} cases entered investigation; "
            "96 INCOMPLETE rows without findings were measured in the original output at the start of this change.", ""]
    for mode in modes:
        full_path = directory / f"full_run_{mode}.json"
        if full_path.exists():
            full = json.loads(full_path.read_text())
            lines += [f"- {mode.capitalize()}: **{full['uncertain_cases']}/{full['requests']}** routed to investigation; "
                f"{full.get('cases_with_diagnostics', 'unavailable')} retain diagnostics; "
                f"{full.get('incomplete_without_findings', 'unavailable')} INCOMPLETE rows without findings, "
                f"{full.get('no_verification_cases', 'unavailable')} have no available verification under the explicit empty-evidence status convention. "
                "Reasons: " + "; ".join(f"{k}: {v}" for k, v in full.get("investigation_reason_counts", {}).items()) + "."]
    lines += ["", "Reducing the queue is not equivalent to resolving all missing evidence. Workflow ambiguity and missing participant records stay diagnostic. "
        "Groq remains stubbed, so live calls and tokens are zero. The compact case prompt excludes full workflow/observation dumps. "
        "The 200K-token daily budget must still be enforced against real provider usage when live transport is implemented; no quota-capacity claim is made from stub counts.", ""]
    lines += ["## Additional participant-created evaluation cases", "",
        "These fixtures are independent synthetic unit scenarios. Their IDs and expectations occur only in tests/evaluation, never in prediction logic.", ""]
    for item in custom:
        lines.append(f"- **{item['name']}**: {item['description']} Result: {'PASS' if item['passed'] else 'FAIL'}.")
    lines += ["", "## Failures found and improvements made", "",
        "The first implementation separates lifetime ownership from cutoff-limited observations, joins log start/completion lines across five formats, "
        "keeps replicas separate, avoids treating deletion-worker results as state proof, and blocks post-cutoff citations in serialization. "
        "No case-to-resource numeric mapping, public-answer lookup, or hidden truth is used.", "",
        "Remaining missing-resource failures include erased/anonymized records with no participant-visible ownership edge. "
        "Typed resource IDs absent from all eligible subject links cannot be recovered safely by guessing. "
        "Detailed source selection and historical snapshots can differ from the public canonical citation. "
        "PDF/screenshot semantic extraction and uncertain-case tool investigation remain deferred to the requested Groq stubs; local text/OCR extraction is cached.", "",
        "Status follows observed violations; missing proof remains a diagnostic rather than a violation. "
        "Applicable cases with no observed violation and no available verification are COMPLETE with [], explicitly marked status_basis=no_observed_violation_no_verification. "
        "Workflow timing is an inference and remains ambiguous where independent evidence cannot resolve owners. "
        "Public samples have no NOT_APPLICABLE labels; intent coverage is separately tested with synthetic negative and multilingual requests.", "",
        "Structured business-category labels are used as the provisional policy condition when shared-context/retention details are absent; "
        "those caveats stay in diagnostics and do not alone trigger the investigator or override an otherwise compliant observed state. "
        "Review these assumptions before final submission. Full per-case missing/extra steps and uncertainty reasons are in metrics_strict.json and metrics_relaxed.json.", ""]
    if config.live:
        # Replace the historical stub-only narrative with the live evidence and measured comparison.
        start = lines.index('## Full-dataset investigation routing')
        custom_start = lines.index('## Additional participant-created evaluation cases')
        custom_end = lines.index('## Failures found and improvements made')
        lines = lines[:start] + lines[custom_start:custom_end]
        before = json.loads((directory/'baseline_before_llm.json').read_text())
        lines += ['## Historical deterministic baseline and current live pipeline', '']
        for mode, report in reports.items():
            for metric in ['status_accuracy','step_accuracy','field_accuracy','sequence_accuracy','unordered_step_f1']:
                lines += [f"- {mode} {metric}: {before[mode][metric]:.2%} → {report[metric]:.2%} ({(report[metric]-before[mode][metric])*100:+.2f} percentage points)."]
        lines += ['', '## Failures found and improvements made', '',
            'PNG vision reads each image once per model/prompt/content cache key; PDFs use one request over clean pdftotext output for the complete document. Candidate facts are checked against the participant identifier/resource catalogs or bounded OCR matches for PNGs, verbatim text for PDFs, source citations and cutoff times. Unresolved OCR-grounded people are never relabeled as known subjects. The read-only investigator uses the OpenAI tool-call protocol with at most six calls, then code validates candidates and replans affected cases.', '',
            'Intent runs on every unique request text with Ministral and a separate Groq comparison. Missing, ambiguous or conflicting outputs and regex disagreements enter investigation. Final status, policy, operation order and serialization remain code-owned. No hidden labels or sample expected steps enter prediction prompts.', '',
            f"Media validation covered {sum('accepted_facts' in x for x in engine.index.semantic_diagnostics)} media-file units. "
            f"Code accepted {sum(x.get('accepted_facts',0) for x in engine.index.semantic_diagnostics)} of "
            f"{sum(x.get('candidate_facts',0) for x in engine.index.semantic_diagnostics)} candidates. "
            "Rejected candidates remain unused; source IDs and per-file diagnostics are retained in full_run.json. Rejection counts: " +
            "; ".join(f"{reason}: {count}" for reason,count in sorted(Counter(x['reason'] for x in engine.index.semantic_diagnostics if x.get('accepted') is False).items())) + ".", '',
            f"Intent comparison over unique texts: {json.dumps(engine.llm.intent_summary,sort_keys=True)}. Unresolved attribution, unavailable pre-cutoff state and rejected unsupported spans remain diagnostics; no resource IDs are guessed.", '',
            'A first live evaluation exposed an intent-review scope error: deletion-audit confirmation and shared-context redaction requests were incorrectly classified as non-applicable. The intent_review prompt now explains that prior deletion audits and scoped identity removal are applicable; generic access, correction, export and marketing-only requests remain non-deletion. The intermediate measured regression is preserved in intent_scope_regression.json.', '',
            'Sample metrics do not estimate hidden-label full-dataset accuracy. See usage_report.md for measured calls, token accounting, free-tier cost assumptions and paid-equivalent estimates.', '']
        engine.llm.client.write_report(directory/'usage_report.md')
    (directory / "evaluation_report.md").write_text("\n".join(lines))
    full_path=directory/'full_run.json'
    full=json.loads(full_path.read_text()) if full_path.exists() else {}
    if (config.live and full.get('investigation_execution',{}).get('reviewer_cases')
            and full.get('usage',{}).get('run_id')==config.run_id):
        from evaluation.agent_design_report import make_report
        import subprocess
        try:
            make_report(config,reports)
        except subprocess.CalledProcessError:
            print('Current public scores saved; design comparison requires local 838bd2e Git history.')
    else:
        from evaluation.accuracy_report import write_report as write_accuracy_report
        if config.live: write_accuracy_report(config,reports)
        from evaluation.review_report import write_report as write_review_report
        if config.live: write_review_report(config, reports)
    if not all(x["passed"] for x in custom):
        raise SystemExit("Custom scenario failure")


if __name__ == "__main__":
    main()
