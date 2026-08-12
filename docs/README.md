# Documentation

Organised by what you are trying to do, following the
[Diataxis](https://diataxis.fr/) framework. Each quadrant answers a different
question, so start with the one that matches your situation.

## Learning the project

Start here if you have never run it.

| Document | What it gives you |
|---|---|
| [Tutorial: your first run](tutorial-first-run.md) | Environment to working dashboard in about fifteen minutes, on simulated data, ending with why one headline number is a deliberate non-result. |

## Getting a specific task done

You know the basics and want a result.

| Document | Task |
|---|---|
| [How to run on the real UCI data](howto-run-on-real-uci-data.md) | Download and verify the Online Retail II workbook, run the pipeline, confirm the bundle is real rather than simulated. The only path that supports a published claim. |
| [How to tune the contact policy](howto-tune-the-contact-policy.md) | Read the locked policy, diagnose a policy that contacts nobody, and choose a capacity and cost ratio that produce a usable outreach list. |
| [How to add a data source](howto-add-a-data-source.md) | Wire a third source into the loader, config, and CLI without breaking the no-fallback rule. |
| [How to monitor drift after deployment](howto-monitor-drift-after-deployment.md) | Compare a new scoring window against the training window, track the flag rate, and re-check calibration once outcomes land. |

## Looking something up

Complete and factual. Read the part you need.

| Document | Covers |
|---|---|
| [Reference: CLI and configuration](reference-cli.md) | Every flag, every `RunConfig` field, every error message, the make targets, and the helper scripts. |
| [Reference: Python API](reference-python-api.md) | Every public function in `cip`, module by module, with signatures, defaults, and raised exceptions. |
| [Reference: artifacts](reference-artifacts.md) | All 11 output files: every column, dtype, and JSON field, plus the known gaps between what the code writes and what the dashboard reads. |
| [Reference: SQL layer](reference-sql-layer.md) | The three DuckDB queries, their filters, grains, and output columns. |
| [Churn-risk model card](model_card.md) | Intended use, prohibited use, features, calibration, real-data performance, known limitations. |
| [`claims.json`](claims.json) | Machine-readable map from each published claim to its artifact, population, window, uncertainty, and limitation. |

## Understanding why

Design rationale. Read these when a choice in the code looks like extra work.

| Document | Question it answers |
|---|---|
| [Why evaluation is temporal](explanation-temporal-evaluation.md) | Why three snapshots instead of cross-validation, why calibration gets its own period, and why the honest answer was "no clear improvement over recency". |
| [How uncertainty is estimated](explanation-uncertainty.md) | Why every interval resamples customers, why comparisons are paired, and why discrimination is reported alongside calibration. |
| [Why the dashboard reads locked artifacts](explanation-artifact-contract.md) | What the four load-time checks catch, what `run_id` does and does not identify, and exactly what varies between two identical runs. |

## Decisions and context

| Document | Contents |
|---|---|
| [Decision brief](business_recommendations.md) | What the evidence supports, four recommended decisions, and the assumptions behind them. |
| [`../constitution.md`](../constitution.md) | The five principles the codebase enforces, including the non-negotiable ones on evidence and temporal integrity. |
| [`../specs/001-industrial-statistical-hardening/`](../specs/001-industrial-statistical-hardening/) | The specification, plan, research notes, data model, tasks, and JSON schema contracts. |
| [`../README.md`](../README.md) | Project overview, verified real-data results, architecture, and the transaction dictionary. |

## Reading the code directly

| Path | Contents |
|---|---|
| `src/cip/` | The production library. All reusable logic lives here. |
| `sql/` | The three analytics queries. |
| `app/dashboard.py` | Read-only Streamlit app. |
| `tests/` | 19 tests, mostly asserting the boundaries the docs describe (temporal leakage, source fallback, censoring, label rules). |
| `notebooks/00` to `06` | Research narrative. Each imports `cip` rather than reimplementing it, enforced by `scripts/validate_notebooks.py`. |
