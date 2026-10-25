"""Score the 32 public samples in strict and relaxed attribution; labels never enter the engine.

Run: python3 code/evaluation/main.py [--attribution strict|relaxed|both] [--out-dir DIR]
Scores, per-case details and sample predictions go to --out-dir (default .cache/evaluation);
the shipped evaluation and usage reports are curated files and are never rewritten here.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.cli import add_live_arguments, live_config, build_engine
from audit.loaders import read_csv
from audit.serializer import write_output
from evaluation.scoring import evaluate
from evaluation.custom_cases import run_custom_cases

SUMMARY_KEYS = ["status_accuracy", "step_accuracy", "field_accuracy", "sequence_accuracy",
                "unordered_step_f1", "failure_groups", "uncertain_cases"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--attribution", choices=["strict", "relaxed", "both"], default="both")
    parser.add_argument("--out-dir", type=Path, help="Where to write scores and sample predictions")
    add_live_arguments(parser)
    args = parser.parse_args()
    engine = build_engine(live_config(args, "sample"))
    config = engine.config
    directory = args.out_dir or config.root / ".cache" / "evaluation"
    directory.mkdir(parents=True, exist_ok=True)
    cases = engine.inputs["sample_deletion_requests"]
    # Expected output is read only here, after engine initialization.
    expected = read_csv(config.dataset / "sample_output.csv")
    modes = ["strict", "relaxed"] if args.attribution == "both" else [args.attribution]
    for mode in modes:
        decisions = engine.run(cases, mode)
        write_output(directory / f"sample_predictions_{mode}.csv", decisions, cases, engine.citation_times)
        result = evaluate(decisions, expected)
        result["uncertain_cases"] = sum(d.diagnostics["needs_investigation"] for d in decisions)
        result["diagnostics"] = {d.case_id: d.diagnostics for d in decisions}
        (directory / f"metrics_{mode}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(mode, json.dumps({k: result[k] for k in SUMMARY_KEYS}))
    custom = run_custom_cases()
    for item in custom:
        print(f"custom case: {item['name']}: {'PASS' if item['passed'] else 'FAIL'}")
    if not all(x["passed"] for x in custom):
        raise SystemExit("Custom scenario failure")


if __name__ == "__main__":
    main()
