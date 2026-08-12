# Why the dashboard reads locked artifacts

The Streamlit app never touches raw transactions and never fits a model. It loads a
directory of files, verifies their checksums, and renders what it finds. That
constraint is the reason the dashboard can be trusted, and it shapes the whole
write path in `cip.pipeline`.

## The problem

The obvious dashboard design computes what it shows. A user opens the page, the app
reads transactions, fits a model, and renders the result. It works on a laptop
demo and fails in four ways that all look like the same bug, "the numbers changed".

**The numbers change under the reader.** Two people open the dashboard an hour
apart, get different thresholds, and cannot reconcile a decision. Nothing is wrong
with either number and no one can tell which was used.

**Nothing is quotable.** A slide says the model reaches AUC 0.77. Nobody can say
which model, which data, or which code produced it, because the number never
existed as an artifact. It was a value in a process that has since exited.

**The demo path becomes the production path.** A dashboard that can fit a model
will eventually fit one on whatever is convenient, and the first convenient thing
is synthetic data. A simulated result then reaches a slide labelled as a finding.

**Failure is silent and shaped like success.** Stale files, a partial run, or an
artifact from a different code version all render as plausible tables. The reader
has no signal.

The last one is the dangerous one. A dashboard that crashes is annoying. A dashboard
that shows last month's threshold beside this month's customer list, with no
indication, produces confident wrong decisions.

## The approach

The pipeline writes a bundle. The dashboard reads it. There is no other channel.

```
run_pipeline.py
      |
      |  load -> clean -> audit -> DuckDB analytics -> models -> evaluation
      v
data/processed/
      10 artifacts + manifest.json
      manifest records: schema versions, run_id, source hash, row counts,
                        dates, cleaning audit, full configuration, seed,
                        code version, and a SHA-256 for every artifact
      |
      |  load_bundle(): schema check -> existence check -> checksum check
      v
app/dashboard.py  (render only)
```

Four gates run in `cip.artifacts.load_bundle` before a single number is displayed.

**1. The manifest must exist.** No `manifest.json` means no run finished. The
manifest is written last, after every artifact and after the inventory is hashed, so
its presence is the completion signal. A crash halfway leaves artifacts with no
manifest, and the dashboard treats that as no bundle at all rather than reading the
partial set.

**2. Schema versions must match.** `manifest["artifact_schema_version"]` is compared
to the constant in the running code. A mismatch raises
`ArtifactCompatibilityError` telling the reader to rebuild. This is what makes an
artifact format change safe: old bundles are refused rather than misread by new
code that expects a renamed column.

**3. Every inventoried artifact must be present.** The manifest lists what the run
produced. A missing file means the directory is not what the manifest describes.

**4. Every checksum must match.** Each file is re-hashed and compared. This catches
a hand-edited parquet, a half-copied directory, a file replaced from another run,
and the common case of one artifact regenerated while the others were not.

The dashboard wraps the whole call and turns any failure into a visible message
with the command to fix it:

```python
# app/dashboard.py
def _safe_load(directory: Path):
    try:
        return load_bundle(directory), None
    except (FileNotFoundError, ArtifactCompatibilityError, KeyError) as exc:
        return None, str(exc)
```

The user sees a warning saying artifacts are unavailable or incompatible, plus the
`run_pipeline.py` invocation to rebuild. Failing loudly is the feature.

## Provenance travels with the numbers

Verification proves a bundle is internally consistent. It does not say whether the
numbers mean anything, so the manifest carries the context that answers that.

`is_simulation` is the sharpest example. It is `data_source == "synthetic"`,
recorded in both `manifest.json` and `evaluation.json`, and the dashboard renders it
as a red error banner reading "SIMULATION DATA, smoke-test output only". A synthetic
result cannot reach a screen without that banner, because the flag is set by the
pipeline rather than chosen by the person presenting.

The rest of the header exists so a screenshot is self-describing: `run_id`,
`data_source`, `row_count`, `artifact_schema_version`, and `code_version`.
`code_version` is `git rev-parse HEAD` plus `+dirty` when the tree has uncommitted
changes, which is how a bundle admits it came from unversioned code.

`evaluation.json` also carries two definition strings, `retention_definition` and
`revenue_definition`, and the dashboard prints each beside its table. The reason is
in the constitution: terms like "lifetime value" and "next-best action" claim more
than the computation supports. Keeping the definition next to the number makes the
weaker, accurate claim unavoidable.

## Run identity is a hash of inputs, not outputs

`run_id` is the first 16 hex characters of
`sha256(sorted_json(configuration) + str(input_sha256))`. Two consequences follow,
and both surprise people.

**Changing only the output directory changes the run id**, because `output_dir` is a
configuration field. Writing the same analysis to `/tmp/a` and `/tmp/b` yields two
run ids.

**Changing only the code does not change the run id.** The code version is recorded
in the manifest but is not part of the hash. Two bundles with the same `run_id` and
different `code_version` values are different analyses. Compare `code_version`
before treating a `run_id` as an identity.

So `run_id` answers "what inputs were requested", and the artifact checksums answer
"what came out". You need both.

## What actually varies between two identical runs

The specification aims at reproducibility, and the environment is locked hard to
support it: `.python-version` pins the interpreter, `uv sync --locked` installs from
`uv.lock` rather than resolving fresh, and one `seed` threads through the generator,
the model, K-Means, the gap reference simulations, and every bootstrap.

Two runs with identical configuration nevertheless produce different artifact
checksums. Measured here on a 12-core machine, five runs of
`--data-source synthetic --synthetic-customers 400 --bootstrap-samples 60`: five of
ten artifacts differed run to run. Three separate causes, none of them the seed.

**Wall-clock timing.** `evaluation.json` contains
`recommendation.latency_ms.median` and `p95`, measured with `perf_counter` around
each scoring call. These cannot repeat. This alone makes byte-identical
`evaluation.json` impossible.

**Parallel floating-point summation in DuckDB.** `customer_features.sql` computes
`sum(order_revenue)` per customer. DuckDB defaults to one thread per core and does
not fix the reduction order, so sums differ in the last bits. Measured: about 87 of
333 customers differed by up to `1.8e-12`. Those values are `monetary` and
`avg_order_value`, which feed `prepare_matrix` and then K-Means, where a last-bit
change can move a borderline customer across a cluster boundary. That is why
`customer_features.parquet`, `segment_profile.parquet`,
`segment_selection.parquet`, and `segment_model.joblib` all drift together while
`cohort_retention.parquet` and `recommendations.parquet` stay stable.

Setting `threads` to 1 removes it: six repeat runs of the feature query agreed
exactly, against five of five disagreeing at the default.

**Set iteration order.** `mean_recommended_popularity` averages over a Python `set`
of stock codes. String hashing varies with `PYTHONHASHSEED`, iteration order follows,
and floating-point addition is not associative, so the last digit moves. The
manifest records `python_hash_seed`, which reads `"not-set"` unless you export it.

Two things follow for anyone checking reproducibility. First, the statistics are
stable: `chosen_k`, ROC-AUC, NDCG, and every interval endpoint were bit-identical
across all five runs. The drift is in the last bits of derived columns, not in any
reported result. Second, a byte-comparison of manifests is the wrong check. Compare
the reported statistics, or pin `threads`, `PYTHONHASHSEED`, and exclude
`latency_ms`. The procedure is in
[howto-run-on-real-uci-data.md](howto-run-on-real-uci-data.md#step-5-check-reproducibility).

## Trade-offs

**The dashboard is only as fresh as the last run.** There is no "recompute" button
by design. Someone has to run the pipeline, and nothing in the repository schedules
it.

**One hard-coded directory.** The dashboard reads `cip.config.PROCESSED_DIR` with no
override, so a run written elsewhere is invisible to it. Convenient for a single
demo, awkward for comparing two runs.

**Checksums cost a full read.** Every artifact is hashed on every page load. At the
current size this is milliseconds. On a large bundle it would need caching.

**Verification is not validation.** A bundle can pass all four gates and still be
built on the wrong data. The manifest gives a reader the material to notice; it
cannot notice for them.

**Two artifacts leak past the contract's spirit.** Only 6 of the 10 verified
artifacts are loaded, so `segment_selection.parquet`,
`recommendation_user_metrics.parquet`, `cumulative_customer_revenue.parquet`, and
both `.joblib` bundles are checked and then ignored by the dashboard. And
`cumulative_customer_revenue.parquet` is written before the pseudonymisation step,
so it carries source customer IDs even when `pseudonymise_ids` is `True`. The
checksum contract holds; the privacy intent does not. Both are listed in
[reference-artifacts.md](reference-artifacts.md#known-gaps).

**Pickled models are not a portable format.** The `.joblib` files depend on the
`scikit-learn` and `numpy` versions that wrote them. They are a convenience inside
a locked environment, not an export.

## Alternatives considered

A database or feature store would give versioning and multi-reader access. It also
adds a service to run, and the project is a case study meant to be reproduced from
a clean checkout with no infrastructure. Files plus checksums give most of the
guarantee at zero operational cost.

Signing artifacts rather than hashing them would defend against tampering, not just
corruption. The threat model here is staleness and mistakes, so hashes are enough,
and the manifest records the code version rather than proving who ran it.

## Related

- [Reference: artifacts](reference-artifacts.md) documents every file, field, and column.
- [Reference: cip.artifacts](reference-python-api.md#cipartifacts) documents `load_bundle` and the inventory.
- [How to run on the real UCI data](howto-run-on-real-uci-data.md) includes the reproducibility check.
- `constitution.md` states the provenance and honesty rules this design implements.
