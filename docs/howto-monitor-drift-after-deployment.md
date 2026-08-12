# How to monitor drift after deployment

By the end you will have a repeatable check that compares a new scoring window
against the window the model was trained on, reports a PSI per feature, and tells
you when a model has stopped describing your customers.

`cip.monitoring` gives you the measurement. Nothing in the repository schedules it,
stores history, or alerts, so this guide also shows where those gaps sit.

## Prerequisites

- A bundle in `data/processed` containing `churn_model.joblib`, from [the tutorial](tutorial-first-run.md) or [the real-data guide](howto-run-on-real-uci-data.md).
- Access to the transaction source the bundle was built from. The pipeline does not persist the training feature matrix, so the reference window is rebuilt from source.

## Step 1: Recover the reference window

Drift is relative to something. The right reference is the feature distribution at
the **train** snapshot, because that is what the coefficients were fitted on. The
saved bundle carries those snapshot dates for exactly this purpose.

```python
import joblib

bundle = joblib.load("data/processed/churn_model.joblib")
print(bundle["snapshots"])
# {'train': '2025-02-04T00:00:00', 'validation': '2025-06-04T00:00:00',
#  'test': '2025-10-02T00:00:00', 'horizon_days': 90}
```

Rebuild the matrix at that date with the same function the pipeline used:

```python
from cip.data.loader import load_transactions
from cip.scoring.churn_model import make_churn_dataset

tx, _ = load_transactions("synthetic", synthetic_customers=400, seed=42)
snaps = bundle["snapshots"]
X_reference, _ = make_churn_dataset(tx, snaps["train"], snaps["horizon_days"])
```

For a real deployment substitute your own source, for example
`load_transactions("uci", path=Path("data/raw/online_retail_II.xlsx"))`.

Use `make_churn_dataset`, not `sql/customer_features.sql`. The SQL layer measures
as-of the end of the data; the model's features are measured as-of a cutoff. Mixing
them produces drift that is an artifact of the two definitions.

## Step 2: Build the current window

Same function, later cutoff. The cutoff has to leave `horizon_days` of room before
the end of your data, or `make_churn_dataset` raises.

```python
X_current, y_current = make_churn_dataset(tx, snaps["test"], snaps["horizon_days"])
```

In production the cutoff is "now minus the horizon", and `y_current` only exists
once the horizon has elapsed. Feature drift is observable immediately; outcome drift
is observable one horizon later. Track both, on their own clocks.

## Step 3: Compute PSI per feature

Compare on the model's own inputs, in the model's own order:

```python
from cip.monitoring import drift_report
from cip.scoring.churn_model import CHURN_FEATURES

report = drift_report(X_reference, X_current, CHURN_FEATURES)
for name, result in report.items():
    print(f"{name:20s} psi={result['psi']:.4f} {result['status']}")
```

From the reference synthetic run, comparing the train snapshot against the test
snapshot:

```
recency_days         psi=0.2966 review
frequency            psi=0.0467 within_tolerance
monetary             psi=0.0275 within_tolerance
avg_order_value      psi=0.0167 within_tolerance
return_rate          psi=0.0022 within_tolerance
purchase_days_90     psi=0.0451 within_tolerance
purchase_days_180    psi=0.0580 within_tolerance
tenure_days          psi=1.1366 review
```

Read it as an index, not a test. `drift_report` flags `review` at `psi >= 0.20` and
`within_tolerance` below; the conventional reading is under 0.10 as stable, 0.10 to
0.25 as moderate, above 0.25 as material.

Two of these are worth understanding, because they are expected rather than
alarming. `tenure_days` at 1.14 is mechanical: everyone who existed at the train
snapshot is 240 days older at the test snapshot, so the whole distribution shifts
right. `recency_days` at 0.30 moves for a related reason plus real seasonality. High
PSI on a time-anchored feature is a property of comparing two dates, not evidence
that your customers changed.

That is the main trap in feature drift monitoring: some features drift by
construction. Decide per feature what "stable" means before you wire an alert, or
you will alert every window forever.

Under the hood, `population_stability_index` cuts quantile bins on the reference
sample, widens the outer edges to infinity so new extremes land somewhere, and clips
both distributions at `1e-6` to keep the log finite. When the reference has fewer
than three distinct quantile edges it returns `0.0` if the means agree and `inf`
otherwise, which is what happens on a near-constant feature.

## Step 4: Track the score distribution and the flag rate

Feature PSI can be quiet while the decision changes, so check the output too. Score
the current window with the locked bundle, both stages in order:

```python
from cip.scoring.churn_model import decide, predict_churn_proba

risk = bundle["calibrator"].predict(predict_churn_proba(bundle["model"], X_current))
flagged = decide(risk, bundle["threshold"])

print(
    f"mean risk {risk.mean():.4f}  flagged {flagged.sum()}/{len(flagged)}"
    f"  threshold {bundle['threshold']:.2f}"
)
# mean risk 0.7833  flagged 0/333  threshold 1.00
```

Calibration is a separate step from the model. `model.predict_proba` alone returns
uncalibrated scores, and the threshold was locked against calibrated ones, so
skipping the calibrator silently changes who gets flagged.

`flagged 0/333` in this example is the capacity-constrained threshold of 1.00, not a
drift signal. See [How to tune the contact policy](howto-tune-the-contact-policy.md).

You can also PSI the risk score itself, which catches a shift the individual
features hide:

```python
import pandas as pd
from cip.monitoring import population_stability_index

reference_risk = bundle["calibrator"].predict(predict_churn_proba(bundle["model"], X_reference))
print(population_stability_index(pd.Series(reference_risk), pd.Series(risk)))
```

## Step 5: Re-check calibration once outcomes land

After a full horizon has elapsed you have labels, and calibration is the thing most
likely to have decayed:

```python
from cip.evaluation.stats import binary_metrics

metrics = binary_metrics(y_current.to_numpy(), risk)
print({k: round(v, 4) for k, v in metrics.items() if isinstance(v, float)})
print(metrics["calibration_curve"])
```

Compare `roc_auc`, `brier_score`, `ece_10`, `calibration_slope`, and `prevalence`
against the same fields under `churn.candidate` in the bundle's `evaluation.json`.

Ranking usually degrades slowly and calibration quickly. A stable `roc_auc` with a
rising `brier_score` and a `calibration_slope` drifting from 1.0 means the ordering
still works while the probabilities no longer mean what they say. Since the
threshold sits on those probabilities, that combination changes who gets contacted
even though the model "still works".

The baseline was already imperfect on real data: Brier 0.195 and ECE 0.072. Judge
drift against those values, not against zero.

## Verification

Save this as a script and run it on a schedule you choose:

```python
"""Drift check against the window a bundle was trained on."""

import json
from pathlib import Path

import joblib

from cip.data.loader import load_transactions
from cip.monitoring import drift_report
from cip.scoring.churn_model import (
    CHURN_FEATURES,
    decide,
    make_churn_dataset,
    predict_churn_proba,
)

BUNDLE_DIR = Path("data/processed")
bundle = joblib.load(BUNDLE_DIR / "churn_model.joblib")
baseline = json.loads((BUNDLE_DIR / "evaluation.json").read_text())["churn"]["candidate"]
snaps = bundle["snapshots"]

tx, _ = load_transactions("synthetic", synthetic_customers=400, seed=42)
X_reference, _ = make_churn_dataset(tx, snaps["train"], snaps["horizon_days"])
X_current, _ = make_churn_dataset(tx, snaps["test"], snaps["horizon_days"])

report = drift_report(X_reference, X_current, CHURN_FEATURES)
risk = bundle["calibrator"].predict(predict_churn_proba(bundle["model"], X_current))
flagged = decide(risk, bundle["threshold"])

# tenure_days and recency_days drift by construction between two dates.
watched = [f for f in CHURN_FEATURES if f not in ("tenure_days", "recency_days")]
breaches = [f for f in watched if report[f]["psi"] >= 0.20]

print(
    json.dumps(
        {
            "psi": {f: round(report[f]["psi"], 4) for f in CHURN_FEATURES},
            "breaches": breaches,
            "mean_risk": round(float(risk.mean()), 4),
            "flag_rate": round(float(flagged.mean()), 4),
            "baseline_prevalence": round(baseline["prevalence"], 4),
        },
        indent=2,
    )
)

if breaches:
    raise SystemExit(f"PSI review threshold breached: {', '.join(breaches)}")
print("no behavioural drift breach")
```

A passing run prints the PSI block and `no behavioural drift breach`. A breach exits
non-zero, which is enough for a cron job or a CI step to notice.

## What is missing

`cip.monitoring` is two functions. Treat them as building blocks:

| Gap | What it means |
|---|---|
| No scheduling | Nothing runs this. Wire it to cron, Airflow, or a CI job yourself. |
| No history | Each run prints a number and forgets it. Append results to a file or table, or you cannot see a trend. |
| No alerting | The 0.20 threshold is a string in a dict. There is no notification path. |
| No segment breakdown | PSI is computed over the whole population. Drift concentrated in one country or one segment can stay under the aggregate threshold. |
| No categorical support | `population_stability_index` coerces with `pd.to_numeric` and drops what fails, so a text column silently becomes empty and then raises. |
| `drift_report` computes each PSI twice | Once for the value, once for the status. Fine for eight features, wasteful for hundreds. |
| No recommender monitoring | The model card lists ranking coverage, latency, and fallback frequency as things to watch. Those live in `evaluation.json` per run; comparing them across runs is manual. |

The model card names the full monitoring set: feature PSI, prevalence, calibration,
contact volume, and realised outcomes by time and customer group. This guide covers
the first four.

## Troubleshooting

**`PSI requires non-empty numeric reference and current samples`**
One side is empty after numeric coercion. Usually a categorical column, or a cutoff
that produced no rows.

**PSI is `inf`**
The reference has fewer than three distinct quantile edges and the means differ. The
feature is near-constant in the reference window; it is not informative to monitor.

**`Label horizon extends beyond available observations`**
Your cutoff is too close to the end of the data. `make_churn_dataset` needs
`horizon_days` of room after the cutoff.

**Every feature shows high PSI**
Check that both windows came from `make_churn_dataset` rather than one from the SQL
feature layer. The two use different reference points.

**`Evaluation target must contain both classes`**
`binary_metrics` needs churners and non-churners in the current window. A window
that is too short or too small can be single-class.

## Related

- [Reference: cip.monitoring](reference-python-api.md#cipmonitoring)
- [Reference: churn_model.joblib](reference-artifacts.md#churn_modeljoblib) for what the bundle holds and how to score with it.
- [How uncertainty is estimated](explanation-uncertainty.md) for reading the calibration fields.
- `docs/model_card.md` for the monitoring requirements this implements.
