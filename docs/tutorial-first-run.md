# Tutorial: your first run

In about fifteen minutes you will build a working analytics bundle from simulated
retail transactions, read the churn and recommendation results out of it, open the
dashboard, and see why one of the headline numbers is deliberately reported as a
non-result.

You will use the synthetic data source throughout. It runs offline in under a
minute and needs no downloads. Simulated results are never business evidence, and
you will see how the pipeline enforces that.

## What you'll need

- macOS or Linux, a POSIX shell, and `git`.
- [`uv`](https://docs.astral.sh/uv/), the environment manager. Install once: `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- `make`.
- About 1 GB of disk for the environment and artifacts.
- No network access after setup.

You do not need Python installed. `make setup` fetches the pinned interpreter.

Work from the repository root, the directory holding `pyproject.toml`.

## Step 1: Build the environment

```bash
make setup
```

That runs `uv python install 3.11` and `uv sync --locked --all-extras`. The
`--locked` flag installs the exact versions in `uv.lock` rather than resolving
fresh, so your environment matches the one the published results came from.

Confirm it works by running the test suite:

```bash
make test
```

Expected, near the end:

```
19 passed
```

The suite takes several minutes; most of that is the simulation and clustering
inside the pipeline test. All 19 tests should pass. If they do, your environment
can reproduce the analysis.

## Step 2: Run the pipeline

```bash
make pipeline
```

That is `python scripts/run_pipeline.py --data-source synthetic`, writing to
`data/processed`. It takes roughly 50 seconds. You will see progress on stderr and
then the run identity:

```
2026-08-12 ... INFO cip.pipeline starting evidence pipeline source=synthetic output=data/processed
2026-08-12 ... INFO cip.pipeline completed evidence pipeline run_id=7ac358eddd03fea4 artifacts=10
{
  "run_id": "7ac358eddd03fea4",
  "output_dir": "data/processed"
}
```

You just simulated 1,692 customers over four years, cleaned 63,750 transaction
lines, computed cohort retention in DuckDB, selected a cluster count with the gap
statistic, trained and calibrated a churn model across three time periods,
evaluated a recommender against a popularity baseline, and wrote eleven files.

Look at what landed:

```bash
ls data/processed
```

```
churn_model.joblib                    recommendations.parquet
cohort_retention.parquet              segment_model.joblib
cumulative_customer_revenue.parquet   segment_profile.parquet
customer_features.parquet             segment_selection.parquet
evaluation.json                       manifest.json
recommendation_user_metrics.parquet
```

`artifacts=10` and eleven files is not a miscount: the manifest inventories the
other ten and does not hash itself. Each file is documented in
[reference-artifacts.md](reference-artifacts.md).

The `run_id` is a hash of the configuration plus the input file hash, so re-running
the same command gives the same id. Your value should match the one above if you
used the defaults.

## Step 3: Read the results

Nothing here re-computes anything. Every number comes out of the files you just
wrote:

```bash
uv run python -c "
import json
e = json.load(open('data/processed/evaluation.json'))
m = json.load(open('data/processed/manifest.json'))
c = e['churn']
print('simulation? ', m['is_simulation'])
print('rows        ', m['row_count'], 'customers', m['customer_count'])
print('clusters    ', e['chosen_k'], '(' + e['segmentation']['selection_rule'] + ')')
print()
print('churn estimand:', c['estimand'])
print('  ROC-AUC      %.3f  95%% CI [%.3f, %.3f]' % (
    c['candidate']['roc_auc'], c['roc_auc_interval']['lower'], c['roc_auc_interval']['upper']))
print('  recency-only %.3f  <- the baseline that matters' % c['baselines']['recency_only']['roc_auc'])
print('  prevalence   %.3f' % c['candidate']['prevalence'])
print('  policy       threshold %.2f, contacted %d (%.1f%%)' % (
    c['locked_policy']['threshold'], c['locked_policy']['contacted'],
    100 * c['locked_policy']['contact_fraction']))
print()
r = e['recommendation']
print('recommender @K=%d' % r['k'])
print('  NDCG        %.3f  vs popularity %.3f' % (r['candidate']['ndcg'], r['popularity_baseline']['ndcg']))
print('  beats popularity on NDCG:', r['beats_popularity_on_ndcg'])
print('  eligible customers', r['eligible_customers'])
"
```

```
simulation?  True
rows         63750 customers 1692
clusters     6 (gap one-SE subject to stability and minimum-size checks)

churn estimand: risk of no purchase in the 90 days after an as-of snapshot
  ROC-AUC      0.966  95% CI [0.958, 0.973]
  recency-only 0.965  <- the baseline that matters
  prevalence   0.806
  policy       threshold 1.00, contacted 0 (0.0%)

recommender @K=10
  NDCG        0.295  vs popularity 0.080
  beats popularity on NDCG: True
```

Three things in that output are the whole point of the project.

**`simulation? True`.** This came from a generator. The flag is set by the pipeline
from `data_source`, not chosen by whoever presents the result, and it appears in both
the manifest and the evaluation file. Nothing here supports a claim about real
customers.

**ROC-AUC 0.966 against a recency-only baseline of 0.965.** The eight-feature model
is no better than sorting customers by how long since they last bought. An
impressive-looking number next to a baseline that matches it is a non-result, and the
project reports it that way rather than quoting 0.966 alone.

**`contacted 0 (0.0%)`.** The retention policy is flagging nobody. With 80.6% of
customers about to lapse and a contact budget of 20%, every threshold that flags
anyone blows the budget, so the cost rule picks the threshold that flags no one.
That is the rule working as written, and it is the first thing to check before
reading a policy. [How to tune the contact policy](howto-tune-the-contact-policy.md)
walks through fixing it.

Now look at the customer table:

```bash
uv run python -c "
from cip.artifacts import load_bundle
b = load_bundle('data/processed')
c = b['customers']
print(list(c.columns))
print(c.head(5).to_string(index=False))
"
```

`load_bundle` did more than read files. It checked the schema version, confirmed
every artifact in the manifest exists, and re-hashed all ten to compare against the
recorded SHA-256. If any of that failed it would raise instead of returning data.
Customer IDs read as `cust_` plus twelve hex characters, because published artifacts
are pseudonymised.

## Step 4: Open the dashboard

```bash
make dashboard
```

Then open <http://localhost:8501>. The first start is slow, around a minute and a
half while Streamlit and its dependencies load. Wait for
`You can now view your Streamlit app in your browser.`

You should see:

- A red banner reading **SIMULATION DATA, smoke-test output only**. A synthetic bundle cannot reach the screen without it.
- A caption with `run_id`, source, row count, artifact schema version, and code version, so a screenshot describes itself.
- Five sections: retention, segments, churn scoring, the recommender, and evidence.
- The non-causal warning under the churn section.

The dashboard never fits a model and never reads raw transactions. It calls
`load_bundle` and renders. Try this to see what happens when the contract is
violated:

```bash
mv data/processed/manifest.json /tmp/manifest.json.bak
```

Reload the page. Instead of a blank screen or stale numbers, you get a warning
naming the problem and the command to fix it. Put it back:

```bash
mv /tmp/manifest.json.bak data/processed/manifest.json
```

Failing loudly is the design. [Why the dashboard reads locked
artifacts](explanation-artifact-contract.md) explains what each of the four checks
catches.

Stop the server with `Ctrl-C`.

## Step 5: Look at the evidence behind one choice

The bundle carries not just answers but the material behind them. The cluster count
is a good example:

```bash
uv run python -c "
import pandas as pd
s = pd.read_parquet('data/processed/segment_selection.parquet')
print(s[['k','silhouette','gap','gap_se','stability_mean_ari','minimum_cluster_fraction','gap_one_se_selected']].to_string(index=False))
"
```

The chosen `k` is the row where `gap_one_se_selected` is `True`. Read the other
columns before trusting it. If `gap` rises all the way to the top of the candidate
range, the one-SE rule never fired early and selection landed on the last candidate
tested, which says the gap statistic found no stopping point rather than that the
data has that many clusters. `silhouette` often peaks at `k=2`, and
`stability_mean_ari` tells you whether reseeding K-Means returns the same grouping.

That is why the artifact exists. A single `chosen_k` in a dashboard would hide all
of it.

## What you built

You have a verified analytics bundle in `data/processed` and a dashboard that reads
it. More usefully, you have seen the three habits this project is built around:

- **A number travels with its uncertainty and its baseline.** ROC-AUC 0.966 next to recency-only 0.965 tells a different story than 0.966 alone.
- **A number travels with its provenance.** `is_simulation`, `run_id`, `code_version`, and a checksum per artifact, all set by the pipeline rather than by the presenter.
- **The reader gets the evidence, not just the conclusion.** `segment_selection.parquet` lets you disagree with the chosen `k`.

Everything you ran used simulated data. To produce results that mean something,
run the real dataset next.

### Next steps

- [How to run on the real UCI data](howto-run-on-real-uci-data.md), the only path that supports a published claim.
- [How to tune the contact policy](howto-tune-the-contact-policy.md), starting with the zero-contact policy you just saw.
- [Why evaluation is temporal](explanation-temporal-evaluation.md), for why there are three snapshots.
- [Reference: CLI and configuration](reference-cli.md), for the flags and the eight configuration fields the CLI does not expose.
- `notebooks/00` through `06` for the research narrative. They import `cip` rather than reimplementing it.

## Troubleshooting

**`make: command not found` or `uv: command not found`**
Install `uv` with the command in "What you'll need", then reopen your shell so
`~/.local/bin` is on `PATH`.

**`uv sync` fails with `invalid peer certificate: UnknownIssuer`**
A corporate TLS proxy. `pyproject.toml` already sets `native-tls = true` under
`[tool.uv]` to use the system trust store. If it still fails, your CA is not in the
system keychain.

**Tests fail on import, or hang**
The environment is pinned to Python 3.11 in `.python-version` because some newer
resolutions pull a scipy build that deadlocks on import. Check with
`uv run python --version`. If you built the environment another way, `make setup`
rebuilds it against the pin.

**The dashboard shows "Artifacts unavailable or incompatible"**
Expected before your first run, and after a schema change. Run `make pipeline`. If
you wrote a run to a different directory with `--output-dir`, note that the
dashboard only reads `data/processed` and has no path option.

**The dashboard is blank or the browser cannot connect**
First start takes about 90 seconds. Wait for `You can now view your Streamlit app`
in the terminal before reloading.

**No cohort heatmap, and no "customers flagged" count**
Both are known code issues, not something you did: the dashboard looks for column
names (`retention_rate`, `decision`) that the pipeline does not write (it writes
`period_retention_rate` and `prioritised`). See
[reference-artifacts.md](reference-artifacts.md#known-gaps).

**`Churn training target must contain both classes`**
The generated data produced only churners or only non-churners at the training
snapshot. Try a different `--seed` or more `--synthetic-customers`.

**`synthetic_customers must be at least 50`**
Three temporal snapshots need enough customers to be populated. Use 50 or more.
