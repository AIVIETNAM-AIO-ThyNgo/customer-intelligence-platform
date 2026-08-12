# How uncertainty is estimated, and why the unit is the customer

Every headline number in this project ships with an interval, and every interval is
produced by resampling customers. That choice looks like a detail. It is the
difference between an interval you can quote to a decision-maker and one that is
narrower than the truth.

## The problem

An accuracy number on its own cannot answer the only question that matters before
acting: would we see roughly this again on different customers?

Three common answers get it wrong.

**Reporting a point estimate.** "ROC-AUC 0.771" invites the reader to treat 0.771
as the value. On 5,179 test records the sampling variation alone is worth about
plus or minus 0.012. A second model scoring 0.776 is not better, it is
indistinguishable.

**Averaging fold scores and taking their standard error.** Folds from overlapping
training sets are correlated, so their spread understates real variation. The
standard error shrinks with the number of folds, which is an artifact of the
procedure rather than evidence about the population.

**Resampling rows instead of customers.** A customer contributes many transactions.
If the resampling unit is the transaction, heavy buyers are effectively counted as
many independent observations, the sample looks larger than it is, and the interval
narrows. The unit of resampling has to match the unit the claim is about. The claim
is about customers.

There is a fourth failure specific to comparisons. Estimating two models'
intervals separately and checking whether they overlap answers the wrong question.
Both models are scored on the same customers, so their errors move together. An
easy resample lifts both. Comparing marginal intervals throws that pairing away and
usually understates the evidence about the difference.

## The approach

`cip.evaluation.stats` provides three estimators, all percentile bootstrap, all
resampling customers.

### One model, one metric

`customer_bootstrap_interval` draws `n_boot` resamples of the test customers with
replacement, recomputes the metric on each, and reports the 2.5th and 97.5th
percentiles.

```python
from cip.evaluation.stats import customer_bootstrap_interval

interval = customer_bootstrap_interval(y_test, risk, n_boot=500, seed=42)
# {'estimate': 0.7710, 'lower': 0.7580, 'upper': 0.7830,
#  'confidence': 0.95, 'sampling_unit': 'customer', 'valid_resamples': 500}
```

`estimate` is computed on the full sample, not as the mean of resamples, so it does
not move with `n_boot`. `sampling_unit` is recorded in the output so a reader never
has to guess what was resampled. Supported metrics are `roc_auc`, `pr_auc`, and
`brier_score`.

Two guards matter. A resample that happens to contain only one class is skipped,
because ROC-AUC is undefined there. If fewer than `max(30, n_boot // 4)` resamples
survive, the function raises rather than reporting an interval built from a handful
of draws. On a badly imbalanced test set you get an error instead of a confident
number.

### Two models, same customers

`paired_customer_bootstrap` uses one resample index for both models, so the pairing
survives.

```python
from cip.evaluation.stats import paired_customer_bootstrap

effect = paired_customer_bootstrap(y_test, full_model_risk, recency_only_risk, n_boot=500, seed=42)
# {'effect': 0.0045, 'lower': -0.0040, 'upper': 0.0140, ...}
```

Each resample computes `metric(candidate) - metric(baseline)` on the same
customers. The interval is about the difference, which is the quantity the decision
depends on. On the locked real-data test this interval spans zero, and the project
reports the comparison as inconclusive.

Note one asymmetry: the paired function has no floor on valid resamples. If most
resamples are skipped for having one class, it still returns an interval, computed
from however many survived. `valid_resamples` is in the output; read it.

### Metrics already computed per customer

Ranking metrics are per-customer by construction: each eligible customer has their
own NDCG@10. So `paired_mean_bootstrap` takes the per-customer differences and
bootstraps their mean.

```python
from cip.evaluation.stats import paired_mean_bootstrap

lift = paired_mean_bootstrap(
    user_metrics["candidate_ndcg"].to_numpy(),
    user_metrics["baseline_ndcg"].to_numpy(),
    n_boot=500,
    seed=42,
)
# {'effect': 0.0449, 'lower': 0.0388, 'upper': 0.0514,
#  'sampling_unit': 'eligible_customer', ...}
```

`sampling_unit` says `eligible_customer`, not `customer`, because customers with
fewer than two baskets are not in this population at all. The distinction is
recorded rather than glossed, so nobody reads a lift over 4,255 eligible customers
as a lift over all 5,939.

`beats_popularity_on_ndcg` in `evaluation.json` is exactly
`paired_effects.ndcg.lower > 0`. It is a summary of the interval, not a hypothesis
test.

## Why discrimination is not enough

Ranking well and being right about probabilities are different properties. A model
that doubles every true probability ranks perfectly and is useless for deciding how
many people to contact. So `binary_metrics` returns both kinds of evidence:

| Metric | Answers |
|---|---|
| `roc_auc` | Does the model rank churners above non-churners? |
| `pr_auc` | Same, weighted toward the positive class, which matters when prevalence is far from 0.5. |
| `brier_score` | Mean squared error of the probabilities themselves. |
| `log_loss` | Penalty for confident mistakes. |
| `ece_10` | Average gap between predicted and observed rates across 10 equal-width bins. |
| `calibration_intercept`, `calibration_slope` | Refit of the outcome on the score's logit. Slope 1, intercept 0 means no systematic distortion. |
| `calibration_curve` | The per-bin table, so the reader can see where calibration fails rather than trusting one summary. |
| `prevalence` | The base rate, without which none of the above can be judged. |

On the locked real-data test, ROC-AUC 0.771 comes with Brier 0.195 and ECE 0.072 at
56.9% prevalence. The model ranks reasonably and its probabilities are noticeably
off. Both facts are published. A threshold chosen against those probabilities
inherits the calibration error, which is why the model card lists monitoring
calibration as a deployment requirement.

`expected_calibration_error` uses equal-width bins, so a model whose predictions
pile up in one region has most of its bins nearly empty. The bin weighting keeps the
summary honest, and `calibration_curve` shows the concentration. In the reference
synthetic run, 219 of 333 test customers land in the top bin.

## Trade-offs

**The bootstrap assumes the customers you have represent the customers you care
about.** Resampling estimates sampling variation, nothing else. It cannot see
temporal drift, a change in the product mix, or the fact that this dataset is one
UK retailer from 2009 to 2011. A 95% interval of 0.758 to 0.783 says the metric is
stable across customers in this period. It says nothing about next year.

**Percentile intervals are simple and slightly biased.** BCa or bootstrap-t
corrections would improve coverage for skewed statistics. Percentile intervals were
chosen for being readable and having no tuning parameters. For AUC near the middle
of its range the difference is small.

**Cost scales with `n_boot` times metric cost.** Each resample recomputes ROC-AUC,
which sorts the scores. `--bootstrap-samples 500` is the default; the reference
synthetic runs here used 60 for speed. Fewer resamples make the interval endpoints
themselves noisy, so the endpoints are quantiles of a small sample. Keep the default
for anything reported.

**Skipping single-class resamples biases toward balanced samples.** The alternative
is to fail, and the guard on `valid_resamples` catches the case where the bias would
be large.

**Seeds make intervals reproducible, not correct.** Every estimator takes `seed`,
and the manifest records it, so an interval can be regenerated exactly. A
reproducible interval built on a leaky evaluation is still wrong. This document is
about the second half of the honesty problem; the first half is
[explanation-temporal-evaluation.md](explanation-temporal-evaluation.md).

## Alternatives considered

The repository's constitution rules out significance-only reporting: results "MUST
report practical effect sizes and uncertainty, not significance alone". A paired
t-test over fold scores was the design in an earlier commit and was replaced,
because folds from overlapping training sets are not independent replicates.

An analytic ROC-AUC standard error, such as Hanley and McNeil, would be cheaper.
It does not extend to the paired comparison against recency-only, and it does not
apply at all to the per-customer ranking metrics. One resampling scheme covers all
three cases with the same stated unit.

## Related

- [Why evaluation is temporal](explanation-temporal-evaluation.md)
- [Reference: cip.evaluation.stats](reference-python-api.md#cipevaluationstats)
- [Reference: evaluation.json](reference-artifacts.md#evaluationjson)
- `docs/claims.json` maps each published claim to its artifact, population, window, uncertainty, and limitation.
