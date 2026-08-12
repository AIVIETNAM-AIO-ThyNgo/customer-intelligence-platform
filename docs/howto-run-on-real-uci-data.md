# How to run the pipeline on the real UCI data

By the end you will have a verified copy of the Online Retail II workbook and a
bundle of artifacts in `data/processed` built from real transactions, with
`is_simulation: false` in the manifest.

Every headline claim in this project has to come from this path. A synthetic run is
a smoke test and is labelled as one everywhere it appears.

## Prerequisites

- A working environment. Run [the tutorial](tutorial-first-run.md) first, or at least `make setup`.
- About 45 MB of disk for the workbook, plus roughly 250 MB for the artifacts.
- Network access for the download only. The pipeline itself is offline.
- The real run takes noticeably longer than the synthetic one: about 800,000 rows and 5,939 customers, against 13,000 rows in the smoke test.

## Step 1: Download the workbook

The dataset is UCI Machine Learning Repository dataset 502, licensed CC BY 4.0.
Download `online_retail_II.xlsx` from
<https://archive.ics.uci.edu/dataset/502/online+retail+ii> into `data/raw/`.

```bash
mkdir -p data/raw
# save online_retail_II.xlsx into data/raw/
ls -lh data/raw/online_retail_II.xlsx
```

The workbook has two sheets covering 1 December 2009 to 9 December 2011. The loader
reads every sheet and concatenates them, so keep the file intact rather than
exporting one sheet.

## Step 2: Verify the checksum

```bash
shasum -a 256 data/raw/online_retail_II.xlsx
```

Expected, as recorded in the README on 2026-08-02:

```
bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980
```

If your hash differs, the file is a different version or a re-export. You can still
run the pipeline, but your results will not be comparable to the published ones and
you should say so. The pipeline records whatever hash it finds in
`manifest.input_sha256`, so the difference stays visible rather than silent.

The archive as distributed hashes to
`572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`.

## Step 3: Run the pipeline

The source is explicit and there is no fallback. Both flags are required.

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source uci \
  --input-path data/raw/online_retail_II.xlsx \
  --output-dir data/processed
```

Expected output, with your own `run_id`:

```json
{
  "run_id": "c406cbf65eb53179",
  "output_dir": "data/processed"
}
```

Progress lines go to stderr:

```
2026-08-02 ... INFO cip.pipeline starting evidence pipeline source=uci output=data/processed
2026-08-02 ... INFO cip.pipeline completed evidence pipeline run_id=c406cbf65eb53179 artifacts=10
```

`artifacts=10` is the inventory count. The directory holds 11 files, because the
manifest does not inventory itself.

Writing to `data/processed` is what makes the run visible to the dashboard, which
reads that directory and has no path option.

## Step 4: Confirm it really used the real data

Four fields distinguish a real run from a smoke test. Check all four.

```bash
uv run python -c "
import json
m = json.load(open('data/processed/manifest.json'))
print('data_source      ', m['data_source'])
print('is_simulation    ', m['is_simulation'])
print('input_sha256     ', m['input_sha256'])
print('rows / customers ', m['row_count'], '/', m['customer_count'])
print('dates            ', m['date_min'], '->', m['date_max'])
print('code_version     ', m['code_version'])
print('cleaning_audit   ', json.dumps(m['cleaning_audit'], indent=2))
"
```

You want `data_source` of `uci`, `is_simulation` of `False`, a non-null
`input_sha256`, and a `cleaning_audit` with non-zero exclusion counts. The published
run cleaned 797,815 rows for 5,939 identified customers.

Non-zero exclusions are the sign that real data arrived: the raw workbook contains
rows with no customer ID, non-positive prices, and duplicates. If every exclusion
count is zero you are almost certainly still looking at a synthetic bundle, because
the generator only produces clean rows.

Also check that `code_version` has no `+dirty` suffix if you intend to publish the
result. `+dirty` means the working tree had uncommitted changes, so the code that
produced the bundle is not recoverable from git.

## Step 5: Check reproducibility

Do not compare manifests byte for byte. Three things vary between two identical
runs, none of them a statistic: wall-clock `latency_ms`, DuckDB's parallel
floating-point sums, and Python's set iteration order. See
[explanation-artifact-contract.md](explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs).

Compare the reported statistics instead:

```bash
for d in /tmp/cip_a /tmp/cip_b; do
  PYTHONPATH=src uv run python scripts/run_pipeline.py \
    --data-source uci --input-path data/raw/online_retail_II.xlsx --output-dir "$d"
done

uv run python -c "
import json
def stats(p):
    e = json.load(open(f'{p}/evaluation.json'))
    return {
        'chosen_k': e['chosen_k'],
        'churn_auc': e['churn']['candidate']['roc_auc'],
        'churn_brier': e['churn']['candidate']['brier_score'],
        'auc_ci': (e['churn']['roc_auc_interval']['lower'], e['churn']['roc_auc_interval']['upper']),
        'vs_recency': e['churn']['recency_only_auc_effect']['effect'],
        'threshold': e['churn']['locked_policy']['threshold'],
        'ndcg': e['recommendation']['candidate']['ndcg'],
        'ndcg_lift': e['recommendation']['paired_effects']['ndcg']['effect'],
    }
a, b = stats('/tmp/cip_a'), stats('/tmp/cip_b')
print('REPRODUCIBLE' if a == b else 'DIFFERS'); print(a)
"
```

Every statistic should match exactly. If you want byte-identical artifacts as well,
pin the two sources of nondeterminism that are under your control:

```bash
PYTHONHASHSEED=0 PYTHONPATH=src uv run python scripts/run_pipeline.py ...
```

and add `con.execute("SET threads TO 1")` in `get_duckdb_connection`. `latency_ms`
will still differ.

## Step 6: Read the result honestly

Pull the numbers a decision would rest on:

```bash
uv run python -c "
import json
e = json.load(open('data/processed/evaluation.json'))
c, p = e['churn'], e['churn']['locked_policy']
print('estimand        ', c['estimand'])
print('snapshots       ', c['snapshots'])
print('test population ', c['populations']['test'], 'prevalence', round(c['candidate']['prevalence'], 3))
print('ROC-AUC         ', round(c['candidate']['roc_auc'], 4),
      'CI', [round(v, 4) for v in (c['roc_auc_interval']['lower'], c['roc_auc_interval']['upper'])])
print('vs recency-only ', round(c['recency_only_auc_effect']['effect'], 4),
      'CI', [round(v, 4) for v in (c['recency_only_auc_effect']['lower'], c['recency_only_auc_effect']['upper'])])
print('calibration     ', 'Brier', round(c['candidate']['brier_score'], 3), 'ECE', round(c['candidate']['ece_10'], 3))
print('policy          ', 'threshold', p['threshold'], 'contacted', p['contacted'], f\"({p['contact_fraction']:.1%})\")
r = e['recommendation']
print('NDCG@%d         ' % r['k'], round(r['candidate']['ndcg'], 4), 'vs popularity', round(r['popularity_baseline']['ndcg'], 4))
print('beats popularity', r['beats_popularity_on_ndcg'])
"
```

Three checks before you quote anything:

1. **Does the recency comparison interval cross zero?** On the published run it does (-0.0040 to +0.0140). That means the eight-feature model did not clearly beat one column, and the honest report says so.
2. **Is `contacted` greater than zero?** A capacity constraint can eliminate every threshold except 1.0, which contacts nobody. See [How to tune the contact policy](howto-tune-the-contact-policy.md).
3. **Is calibration good enough for the decision?** Brier 0.195 with ECE 0.072 means the probabilities are usable for ranking and shaky as absolute risks.

## Verification

You are done when all of these hold:

```bash
uv run python -c "
from cip.artifacts import load_bundle
b = load_bundle('data/processed')
m = b['manifest']
assert m['data_source'] == 'uci' and not m['is_simulation']
assert m['input_sha256'] is not None
assert sum(m['cleaning_audit'][k] for k in
           ('missing_customer_rows','invalid_price_rows','duplicate_rows')) > 0
assert len(m['artifacts']) == 10
print('real-data bundle verified:', m['run_id'], m['row_count'], 'rows')
"
```

`load_bundle` re-hashes every artifact, so a pass also proves the bundle is
internally consistent.

Then open the dashboard and confirm the green "Real dataset (UCI Online Retail II)"
banner rather than the red simulation error:

```bash
make dashboard
```

## Troubleshooting

**`--input-path is required when --data-source=uci`**
`RunConfig.validate` refuses to guess a path. Pass `--input-path`.

**`UCI source not found: data/raw/online_retail_II.xlsx`**
Wrong path or the download did not land. Check with `ls -lh data/raw/`.

**`UCI input must be an .xlsx, .xls or documented .csv conversion`**
The suffix is not recognised. Keep the original `.xlsx`. If you must convert to CSV,
document the conversion, because the checksum will no longer match the published
one.

**`Missing required transaction columns: ...`**
The sheet does not carry the expected headers. The loader maps both Online Retail I
and II spellings (`Invoice`/`InvoiceNo`, `Price`/`UnitPrice`,
`Customer ID`/`CustomerID`). A re-exported file with renamed headers needs its own
mapping.

**`At least 180 feature days plus three temporal label windows are required`**
The history is too short for three snapshots. With the default 90-day horizon and
120-day spacing you need roughly 570 days. Do not shorten the workbook.

**`Churn training target must contain both classes`**
The training snapshot produced only churners or only non-churners. Adjust
`horizon_days` or `snapshot_spacing_days` through a `RunConfig`, since neither has a
CLI flag.

**`ArtifactCompatibilityError` in the dashboard**
The bundle is stale, partial, or from another schema version. Re-run the pipeline
into `data/processed`.

**Reading the workbook is slow**
`pd.read_excel` over 45 MB and two sheets is minutes, not seconds, and it dominates
the run. It happens once per run and is not cached.

## Related

- [Tutorial: your first run](tutorial-first-run.md) for the synthetic path and the dashboard.
- [Reference: CLI](reference-cli.md) for every flag and error message.
- [Reference: artifacts](reference-artifacts.md) for what each output file contains.
- [Why evaluation is temporal](explanation-temporal-evaluation.md) for what the snapshots mean.
- `docs/business_recommendations.md` and `docs/claims.json` for the published claims from run `c406cbf65eb53179`.
