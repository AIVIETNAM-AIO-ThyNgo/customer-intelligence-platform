"""Versioned artifact writing and dashboard-safe loading."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from cip.provenance import ARTIFACT_SCHEMA_VERSION, sha256_file


class ArtifactCompatibilityError(RuntimeError):
    pass


def write_json(path: Path, payload: dict | list) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n")


def artifact_inventory(directory: Path) -> dict[str, dict[str, Any]]:
    inventory = {}
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.name != "manifest.json":
            inventory[path.name] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    return inventory


def load_bundle(directory: Path) -> dict[str, Any]:
    directory = Path(directory)
    manifest_path = directory / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}. Run the pipeline first.")
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("artifact_schema_version") != ARTIFACT_SCHEMA_VERSION:
        raise ArtifactCompatibilityError(
            f"Artifact schema {manifest.get('artifact_schema_version')} is incompatible with "
            f"dashboard schema {ARTIFACT_SCHEMA_VERSION}; rebuild artifacts."
        )
    for name, metadata in manifest.get("artifacts", {}).items():
        path = directory / name
        if not path.exists():
            raise ArtifactCompatibilityError(f"Manifest artifact is missing: {name}")
        if sha256_file(path) != metadata["sha256"]:
            raise ArtifactCompatibilityError(
                f"Artifact checksum mismatch: {name}; rebuild artifacts."
            )
    return {
        "manifest": manifest,
        "evaluation": json.loads((directory / "evaluation.json").read_text()),
        "customers": pd.read_parquet(directory / "customer_features.parquet"),
        "cohorts": pd.read_parquet(directory / "cohort_retention.parquet"),
        "segments": pd.read_parquet(directory / "segment_profile.parquet"),
        "recommendations": pd.read_parquet(directory / "recommendations.parquet"),
    }
