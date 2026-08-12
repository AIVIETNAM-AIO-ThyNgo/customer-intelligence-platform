"""Runtime configuration for reproducible pipeline runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
RANDOM_SEED = 42

DataSource = Literal["synthetic", "uci"]
RecommendationMode = Literal["replenishment", "discovery"]


@dataclass(frozen=True)
class RunConfig:
    """All values that can change a run's outputs.

    Paths are resolved by the caller; the package never silently searches for data.
    """

    data_source: DataSource = "synthetic"
    input_path: Path | None = None
    output_dir: Path = PROCESSED_DIR
    seed: int = RANDOM_SEED
    synthetic_customers: int = 2_000
    horizon_days: int = 90
    snapshot_spacing_days: int = 120
    recommendation_k: int = 10
    recommendation_mode: RecommendationMode = "replenishment"
    offer_cost: float = 1.0
    missed_opportunity_cost: float = 5.0
    contact_capacity_fraction: float = 0.20
    pseudonymise_ids: bool = True
    bootstrap_samples: int = 500

    def validate(self) -> RunConfig:
        if self.data_source == "uci" and self.input_path is None:
            raise ValueError("--input-path is required when --data-source=uci")
        if not 0 < self.contact_capacity_fraction <= 1:
            raise ValueError("contact_capacity_fraction must be in (0, 1]")
        if self.horizon_days < 1 or self.snapshot_spacing_days < self.horizon_days:
            raise ValueError("snapshot spacing must be at least the label horizon")
        if self.synthetic_customers < 50:
            raise ValueError("synthetic_customers must be at least 50")
        return self

    def to_dict(self) -> dict:
        values = asdict(self)
        values["input_path"] = str(self.input_path) if self.input_path else None
        values["output_dir"] = str(self.output_dir)
        return values
