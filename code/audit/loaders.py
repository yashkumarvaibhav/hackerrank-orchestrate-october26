"""Only explicitly allowlisted participant CSVs can enter the prediction engine."""
from __future__ import annotations
from typing import TYPE_CHECKING

import csv
from pathlib import Path

if TYPE_CHECKING:
    from pathlib import Path
    from .models import Row

INPUTS = {"deletion_requests.csv", "sample_deletion_requests.csv", "user_identities.csv",
          "user_audit_log.csv", "system_activity.csv", "deletion_rules.csv", "evidence_files.csv"}


def read_csv(path: str | Path) -> list[Row]:
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def load_inputs(dataset: Path) -> dict[str, list[Row]]:
    return {name.removesuffix(".csv"): read_csv(dataset / name) for name in sorted(INPUTS)}


def evidence_path(dataset: Path, relative: str) -> Path:
    path = (dataset / relative).resolve()
    if not path.is_relative_to((dataset / "evidence").resolve()):
        raise ValueError("Evidence path escapes participant evidence directory")
    return path
