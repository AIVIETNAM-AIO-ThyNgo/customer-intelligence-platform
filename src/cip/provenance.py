"""Run identity, file hashing, pseudonymisation and manifest helpers."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

MANIFEST_SCHEMA_VERSION = "1.0.0"
ARTIFACT_SCHEMA_VERSION = "1.0.0"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def code_version(project_root: Path) -> str:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=project_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        return f"{commit}{'+dirty' if dirty else ''}"
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def pseudonymise_customer_id(customer_id: object, salt: str = "cip-portfolio-v1") -> str:
    payload = f"{salt}:{customer_id}".encode()
    return f"cust_{hashlib.sha256(payload).hexdigest()[:12]}"


def build_manifest(
    *,
    config: dict[str, Any],
    transactions: pd.DataFrame,
    cleaning_audit: dict,
    project_root: Path,
    input_path: Path | None,
    artifacts: dict[str, dict],
) -> dict[str, Any]:
    source_hash = sha256_file(input_path) if input_path and input_path.exists() else None
    stable_config = json.dumps(config, sort_keys=True, default=str).encode()
    run_id = hashlib.sha256(stable_config + str(source_hash).encode()).hexdigest()[:16]
    return {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
        "run_id": run_id,
        "run_timestamp_utc": datetime.now(UTC).isoformat(),
        "data_source": config["data_source"],
        "is_simulation": config["data_source"] == "synthetic",
        "input_path": str(input_path) if input_path else None,
        "input_sha256": source_hash,
        "row_count": len(transactions),
        "customer_count": int(transactions["customer_id"].nunique()),
        "date_min": transactions["invoice_date"].min().isoformat(),
        "date_max": transactions["invoice_date"].max().isoformat(),
        "cleaning_audit": cleaning_audit,
        "configuration": config,
        "code_version": code_version(project_root),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED", "not-set"),
        "artifacts": artifacts,
    }
