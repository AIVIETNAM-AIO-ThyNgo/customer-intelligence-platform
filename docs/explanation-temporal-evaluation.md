# Why evaluation is temporal

Most churn tutorials build one table of customer features, attach a churn label,
and run cross-validation. This project refuses that design. Understanding why
explains most of the structure in `cip.scoring.churn_model` and most of what looks
like extra work in `cip.pipeline`.

## The problem

Two failures hide inside the tutorial approach, and both inflate reported accuracy.

**Features that already know the answer.** Compute `recency_days` as "days since
the last purchase, measured from the end of the dataset", then label a customer as
churned if they made no purchase in the last 90 days. Recency now contains the
label. A customer who bought nothing in the final 90 days has recency of at least
90. The model learns `recency >= 90 implies churned` and reports an AUC near 1.0.
Nothing was predicted. The feature and the label were measured over overlapping
time.

**Folds that share time.** K-fold splits rows at random. Customer A's behaviour in
March lands in the training fold while Customer B's March behaviour lands in
validation, and B's behaviour is partly driven by the same promotions, seasonality,
and stock levels as A's. The folds are not independent samples from a population,
they are slices of one correlated time series. Averaging fold scores then produces
a tight confidence interval around a number that will not hold next quarter.

Both failures are invisible in the output. The metrics look excellent. They look
excellent because the evaluation asked an easier question than the one the business
has, which is "given what we know today, who will stop buying".

## The approach

Fix a point in time, look only backwards to build features, and only forwards to
build the label.

```
                    train              validation             test
   history            |                    |                    |
  ---------------------+--------------------+--------------------+------->  time
                       |<-- 90d label -->|  |<-- 90d label -->|  |<-- 90d -->|
                       ^                    ^                    ^
                 fit the model      calibrate + lock       measure once
                                     the threshold
```

`choose_temporal_snapshots` places these backwards from the last observation:

```python
test = max(invoice_date) - horizon_days  # 90 days of label room at the end
validation = test - snapshot_spacing_days  # 120 days earlier
train = validation - snapshot_spacing_days  # 120 days earlier again
```

It raises `ValueError` unless at least 180 days of history precede the train
snapshot, so the earliest model still has features to learn from.

Each snapshot is turned into a dataset by `make_churn_dataset`, which enforces the
boundary in code rather than by convention:

- Features use rows where `invoice_date < cutoff`. Nothing at or after the cutoff can enter a feature.
- The label uses rows in `[cutoff, cutoff + horizon_days)`. It is `1` when the customer made no purchase in that window.
- `recency_days` is measured from the cutoff, not from the end of the dataset. This is what makes the feature honest: at the train snapshot it can only know purchases before that date.
- Customers with less than `minimum_history_days` of tenure (30 by default) are dropped, because a customer who appeared last week has no behaviour to model.

The three snapshots have different jobs, and no snapshot does two jobs:

| Snapshot | Job |
|---|---|
| train | Fit the logistic regression. |
| validation | Fit the Platt calibrator, run the cost/capacity threshold sweep, lock the threshold. |
| test | Score once. Produce the reported metrics and intervals. |

`evaluation.json` records `threshold_selected_on: "validation"` and
`final_test_used_for_selection: false` so a reader can check the claim rather than
trust it.

## Why calibration gets its own period

A logistic regression's output is already a number between 0 and 1, but that does
not make it a probability you can act on. Platt scaling refits the score's logit
against the outcome, which corrects systematic over- or under-confidence.

Fitting the calibrator on the training snapshot would mostly memorise the training
fit's optimism. Fitting it on the test snapshot would use the answers. So it goes on
validation, and `evaluation.json.calibration_method` states exactly that:
`"Platt scaling fitted on validation predictions only"`.

The threshold sweep runs on the same calibrated validation scores. That ordering
matters: a threshold means something different against calibrated and uncalibrated
scores, so both have to be locked in the same place, on data that is neither the
training set nor the final test.

`PlattCalibrator.fit` degrades to a pass-through when the target has fewer than two
classes, rather than raising. That keeps small runs alive, and it means a
degenerate validation window silently yields uncalibrated probabilities. The
`calibration_intercept` and `calibration_slope` in `evaluation.json` are the check:
a slope far from 1 means the numbers are not on a probability scale.

## Why the baselines are prevalence and recency

A model needs something to beat, and the honest comparison is the cheapest thing
that would work. This project uses two:

**Prevalence** predicts the training churn rate for everyone. Its ROC-AUC is 0.5 by
construction, but its Brier score is not trivial to beat, which is a useful check
on calibration rather than ranking.

**Recency alone** is a logistic regression on `recency_days`, separately calibrated
the same way. This is the baseline that matters, because "contact the customers who
have not bought in a while" is what a team does without a model, using one column
and no pipeline.

On the locked real-data test, the full eight-feature model scored ROC-AUC 0.771
against recency-only, with a paired difference of +0.0045 and a 95% interval of
-0.0040 to +0.0140. The interval includes zero. The project reports that as
inconclusive rather than as a win, in the README, the model card, and
`docs/claims.json`.

That result is the payoff of the design, not a disappointment. An evaluation that
leaked time would have shown a large improvement, the model would have shipped, and
the gap would have appeared in production. Here the honest answer arrived before
the deployment: seven extra features did not clearly beat one column, so the
complexity is not yet justified.

## Why the recommender is split per customer, not by date

Ranking has the same leakage risk in a different shape.
`temporal_last_basket_split` holds out each eligible customer's **last** basket and
trains on everything earlier.

The critical detail is that held-out invoices are removed from the training frame
for every customer at once, before item-item similarities are computed. If they
were removed only per customer at scoring time, Customer A's future basket would
still be in the matrix that produces the similarities used to score Customer A.
Cosine similarity over the full matrix would quietly carry the answer.

`tests/test_action.py::test_temporal_last_basket_never_appears_in_training` asserts
that boundary directly.

The baseline is popularity, scored on identical customers with identical held-out
baskets. Popularity is the right comparison because it is what a shop does with no
model: show the best sellers. Beating it is the minimum bar, and unlike the churn
result, the recommender does beat it: NDCG@5 0.120 against 0.075, a paired lift of
0.0449 with a 95% interval of 0.0388 to 0.0514.

## Trade-offs

This design costs real things, and they are worth naming.

**Less data per model.** Three snapshots spaced 120 days apart with a 90-day
horizon consume roughly a year at the end of the dataset. The model trains on one
snapshot rather than on all customers across all time.

**One shot at the test.** The final period is used once. There is no legitimate way
to iterate against it, which is the point, but it means a disappointing result
cannot be tuned away. It has to be reported.

**Wider intervals.** Customer-level bootstrap intervals on a single test snapshot
are wider than averaged K-fold standard errors. The tighter interval was never
real; see [explanation-uncertainty.md](explanation-uncertainty.md).

**Sensitivity to snapshot placement.** `horizon_days` and `snapshot_spacing_days`
change the population, the prevalence, and the difficulty of the task. A 90-day
horizon on this dataset gives 56.9% prevalence on the locked test, which is a very
different problem from a 30-day horizon. Those two values are recorded in every
manifest for that reason.

**Still not causal.** Everything above buys an honest predictive estimate.
It does not buy a treatment effect. The model ranks who is likely to lapse, not
who would respond to being contacted. `_policy_metrics` attaches a warning to
every locked policy saying so, and the model card lists causal uplift claims as
prohibited use. Getting from here to "our campaign retained N customers" needs a
randomised holdout, not a better model.

## Alternatives considered

The repository's own constitution rules out the main alternative explicitly:
"Fold-level scores from overlapping K-fold training sets MUST NOT be treated as
independent replicates." Nested cross-validation would fix selection bias but not
the temporal correlation between folds, so it was not adopted.

A rolling-origin design with many snapshots would use the history better and give a
sense of stability over time. It also multiplies compute and needs a way to combine
correlated per-snapshot estimates. The three-snapshot design is the smaller version
of the same idea: separate periods for fitting, locking, and measuring.

## Related

- [How uncertainty is estimated](explanation-uncertainty.md)
- [Reference: Python API, cip.scoring.churn_model](reference-python-api.md#cipscoringchurn_model)
- [How to tune the contact policy](howto-tune-the-contact-policy.md)
- `docs/model_card.md` for intended and prohibited use of the churn model.
