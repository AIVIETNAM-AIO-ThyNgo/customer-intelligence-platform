# How to tune the contact policy

By the end you will be able to read the locked policy in `evaluation.json`, tell
whether the capacity constraint or the cost assumption is driving the threshold,
and choose values that produce a usable outreach list.

The policy converts calibrated churn probabilities into a yes/no decision per
customer. Three inputs shape it: `offer_cost`, `missed_opportunity_cost`, and
`contact_capacity_fraction`. Only the last has a CLI flag.

## Prerequisites

- A bundle in `data/processed`, from [the tutorial](tutorial-first-run.md) or [the real-data guide](howto-run-on-real-uci-data.md).
- Familiarity with the temporal snapshots, because the threshold is locked on validation and measured on test. See [explanation-temporal-evaluation.md](explanation-temporal-evaluation.md).

## Step 1: Read the locked policy

```bash
uv run python -c "
import json
p = json.load(open('data/processed/evaluation.json'))['churn']['locked_policy']
for k in ('threshold','contacted','contact_fraction','true_positive','false_positive',
          'false_negative','true_negative','heuristic_cost'):
    print(f'{k:20s} {p[k]}')
"
```

Read `contact_fraction` first. If it is `0.0`, the policy is contacting nobody and
every other number in the block is meaningless. Go to Step 2.

`heuristic_cost` is `false_positive * offer_cost + false_negative *
missed_opportunity_cost`. It is in the units of those assumptions, not currency.

## Step 2: Diagnose a zero-contact policy

`choose_threshold` picks the lowest-cost threshold **among those within capacity**,
and falls back to the whole sweep only when nothing qualifies. When predicted risk
piles up near 1.0, every threshold that flags anyone exceeds capacity, so the only
survivor is `threshold = 1.0`, which flags nobody.

Count how many of the 100 sweep rows are actually eligible:

```bash
PYTHONPATH=src uv run python -c "
from cip.config import RunConfig
from cip.data.loader import load_transactions
from cip.scoring.churn_model import (PlattCalibrator, choose_temporal_snapshots,
    choose_threshold, make_churn_dataset, predict_churn_proba, threshold_sweep,
    train_churn_model)

cfg = RunConfig(synthetic_customers=400)
tx, _ = load_transactions('synthetic', synthetic_customers=cfg.synthetic_customers, seed=cfg.seed)
s = choose_temporal_snapshots(tx, horizon_days=cfg.horizon_days, spacing_days=cfg.snapshot_spacing_days)
Xtr, ytr = make_churn_dataset(tx, s.train, cfg.horizon_days)
Xva, yva = make_churn_dataset(tx, s.validation, cfg.horizon_days)
model = train_churn_model(Xtr, ytr, seed=cfg.seed)
cal = PlattCalibrator().fit(predict_churn_proba(model, Xva), yva)
p = cal.predict(predict_churn_proba(model, Xva))

for cap in (0.20, 0.35, 0.50, 0.80, 1.00):
    sweep = threshold_sweep(yva, p, cfg.offer_cost, cfg.missed_opportunity_cost, cap)
    t = choose_threshold(sweep)
    row = sweep.iloc[(sweep['threshold'] - t).abs().idxmin()]
    print(f'capacity {cap:.2f}: eligible {int(sweep[\"within_capacity\"].sum()):3d}/100 rows'
          f' -> threshold {t:.2f}, contacted {int(row[\"contacted\"])}'
          f' ({row[\"contact_fraction\"]:.1%}), precision {row[\"precision\"]:.3f},'
          f' recall {row[\"recall\"]:.3f}, cost {row[\"expected_cost\"]:.0f}')
"
```

On a 400-customer synthetic run with validation prevalence 0.745:

```
capacity 0.20: eligible   1/100 rows -> threshold 1.00, contacted 0 (0.0%), precision 0.000, recall 0.000, cost 1240
capacity 0.35: eligible   1/100 rows -> threshold 1.00, contacted 0 (0.0%), precision 0.000, recall 0.000, cost 1240
capacity 0.50: eligible   3/100 rows -> threshold 0.98, contacted 166 (49.8%), precision 0.994, recall 0.665, cost 416
capacity 0.80: eligible  67/100 rows -> threshold 0.36, contacted 261 (78.4%), precision 0.889, recall 0.935, cost 109
capacity 1.00: eligible 100/100 rows -> threshold 0.08, contacted 318 (95.5%), precision 0.777, recall 0.996, cost 76
```

At 0.20 and 0.35 the sweep has exactly one eligible row, the one that contacts
nobody. At 0.50 the policy becomes usable and precision is 0.994. This is the rule
working as written, not a bug: with 74.5% of customers about to lapse, a 20% budget
cannot cover them, and the cost function prefers doing nothing over spending the
budget on a fraction.

The `eligible ... rows` count is your diagnostic. One or two means capacity is
binding hard and the threshold is an artifact of the constraint rather than a choice
about cost.

## Step 3: Choose a capacity you can actually staff

`--contact-capacity-fraction` is a fraction of the scored population, not a count.
Convert from a real budget:

```bash
uv run python -c "
import json
e = json.load(open('data/processed/evaluation.json'))
n = e['churn']['populations']['test']
for weekly in (100, 250, 500, 1000):
    print(f'{weekly:5d} contacts -> --contact-capacity-fraction {weekly / n:.4f}')
print('test population:', n)
"
```

Then re-run with it:

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source uci --input-path data/raw/online_retail_II.xlsx \
  --contact-capacity-fraction 0.50 \
  --output-dir data/processed
```

The value must be in `(0, 1]`. `RunConfig.validate` rejects `0` and anything above
`1`.

The population that the fraction applies to is the **test** snapshot, which excludes
customers with under 30 days of tenure and anyone with no pre-cutoff purchases. It
is smaller than your customer count.

## Step 4: Change the cost assumptions

`offer_cost` and `missed_opportunity_cost` have no CLI flags, so use a `RunConfig`.
Their ratio is what matters, not their absolute size.

```python
from pathlib import Path
from cip.config import RunConfig
from cip.pipeline import run

result = run(
    config=RunConfig(
        data_source="uci",
        input_path=Path("data/raw/online_retail_II.xlsx"),
        output_dir=Path("data/processed"),
        offer_cost=1.0,
        missed_opportunity_cost=2.0,  # default is 5.0
        contact_capacity_fraction=0.50,
    )
)
print(result["evaluation"]["churn"]["locked_policy"])
```

Holding capacity at 1.0 on the same synthetic run, the ratio moves the threshold as
you would expect:

```
cost_fn   2.0: threshold 0.57, contacted 235 (70.6%), recall 0.907
cost_fn   5.0: threshold 0.08, contacted 318 (95.5%), recall 0.996
cost_fn  20.0: threshold 0.02, contacted 332 (99.7%), recall 1.000
```

A higher `missed_opportunity_cost` makes a miss expensive, so the threshold drops
and the model contacts almost everyone. That is the cost function doing its job, and
it is also a warning: at a 20:1 ratio the "model" is a rubber stamp. If your policy
contacts more than about 90% of the population, the ranking is not being used and
the capacity constraint is the only thing left doing work.

These two numbers are scenario assumptions, not measured economics. `RunConfig`
records them in the manifest so a reader can see what was assumed, and the
`heuristic_cost` in the policy block is denominated in them.

## Step 5: Verify the policy is not tuned on the test set

Whatever you change, three fields must stay as they are:

```bash
uv run python -c "
import json
c = json.load(open('data/processed/evaluation.json'))['churn']
assert c['threshold_selected_on'] == 'validation'
assert c['final_test_used_for_selection'] is False
assert c['calibration_method'].startswith('Platt scaling fitted on validation')
print('threshold locked on validation; test used once')
"
```

Iterating on capacity or costs and re-reading the test metrics each time is
selecting on the test set by hand. If you sweep several values, decide using the
validation sweep from Step 2 and run the final configuration once.

## Verification

You have a usable policy when all of these hold:

```bash
uv run python -c "
import json
p = json.load(open('data/processed/evaluation.json'))['churn']['locked_policy']
assert p['contacted'] > 0, 'policy contacts nobody; raise capacity (Step 3)'
assert p['contact_fraction'] < 0.90, 'policy contacts nearly everyone; the ranking is not being used'
assert p['true_positive'] > p['false_positive'], 'more wasted contacts than useful ones'
print(f\"contacting {p['contacted']} ({p['contact_fraction']:.1%}), \"
      f\"TP {p['true_positive']} vs FP {p['false_positive']}, threshold {p['threshold']:.2f}\")
"
```

And confirm the list itself exists:

```bash
uv run python -c "
from cip.artifacts import load_bundle
c = load_bundle('data/processed')['customers']
flagged = c[c['prioritised'] == 1]
print(f'{len(flagged)} of {len(c)} customers flagged')
print(flagged.nlargest(5, 'churn_risk')[['customer_id','churn_risk','recency_days','frequency','monetary']].to_string(index=False))
"
```

The column is `prioritised`. The dashboard looks for a column named `decision`,
which no run writes, so its flagged-customer line never renders. See
[reference-artifacts.md](reference-artifacts.md#known-gaps).

## What the policy does not tell you

The output is a prioritised review queue. It is not evidence that contacting these
customers will retain them. `_policy_metrics` attaches this to every locked policy:

> Propensity prioritisation is non-causal; intervention lift requires randomised
> evidence.

To learn whether outreach works, randomise the flagged list into treatment and
control and measure the difference. Until then, `true_positive` counts customers who
were going to lapse and were flagged, not customers who were saved. The model card
lists causal uplift claims as prohibited use.

Also remember that the flagged probabilities inherit the model's calibration error.
On the published real-data run, Brier is 0.195 and ECE 0.072, so a customer at
"0.80 risk" is not reliably an 80% risk. That is tolerable for ordering a queue and
not for a per-customer expected-value calculation.

## Troubleshooting

**`contact_capacity_fraction must be in (0, 1]`**
Values of `0` or above `1` are rejected. Use `1.0` for unconstrained.

**Threshold is 1.00 and `contacted` is 0**
Capacity is binding on every non-trivial threshold. Step 2 quantifies it, Step 3
fixes it.

**Threshold barely moves when capacity changes**
Cost is binding rather than capacity. Check `eligible ... rows` from Step 2: if it
is near 100, capacity is not the constraint, so change the cost ratio in Step 4.

**`contacted` is high but precision is near prevalence**
The threshold is so low that the model is flagging nearly everyone. Lower
`missed_opportunity_cost` or tighten capacity.

**`Churn training target must contain both classes`**
Unrelated to the policy: the training snapshot is degenerate. Adjust `horizon_days`
or `snapshot_spacing_days` through a `RunConfig`.

## Related

- [Reference: cip.scoring.churn_model](reference-python-api.md#cipscoringchurn_model) for `threshold_sweep` and `choose_threshold`.
- [Reference: evaluation.json](reference-artifacts.md#churn) for every field in the policy block.
- [Why evaluation is temporal](explanation-temporal-evaluation.md) for why the threshold is locked on validation.
- `docs/model_card.md` for intended and prohibited use.
