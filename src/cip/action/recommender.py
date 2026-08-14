"""Leakage-safe next-basket recommendation and temporal ranking evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from cip.evaluation.stats import paired_mean_bootstrap


@dataclass
class UserItemData:
    matrix: np.ndarray
    customer_ids: list[int]
    stock_codes: list[str]
    descriptions: dict[str, str]
    popularity: np.ndarray


@dataclass(frozen=True)
class Recommendation:
    stock_code: str
    description: str
    score: float
    explanation: str
    is_popularity_fallback: bool = False

    def to_dict(self) -> dict:
        return {
            "stock_code": self.stock_code,
            "description": self.description,
            "score": self.score,
            "explanation": self.explanation,
            "is_popularity_fallback": self.is_popularity_fallback,
        }


@dataclass(frozen=True)
class TemporalRecommendationSplit:
    train: pd.DataFrame
    test_baskets: dict[int, set[str]]
    eligible_customers: list[int]
    cutoff_by_customer: dict[int, pd.Timestamp]


def temporal_last_basket_split(
    transactions: pd.DataFrame, minimum_baskets: int = 2
) -> TemporalRecommendationSplit:
    purchases = transactions[(transactions["quantity"] > 0) & ~transactions["is_return"]].copy()
    invoice_dates = (
        purchases.groupby(["customer_id", "invoice"])["invoice_date"].min().reset_index()
    )
    counts = invoice_dates.groupby("customer_id")["invoice"].nunique()
    eligible = sorted(int(value) for value in counts[counts >= minimum_baskets].index)
    last_invoice = (
        invoice_dates[invoice_dates["customer_id"].isin(eligible)]
        .sort_values(["customer_id", "invoice_date", "invoice"], kind="stable")
        .groupby("customer_id")
        .tail(1)
    )
    held_out = pd.MultiIndex.from_frame(last_invoice[["customer_id", "invoice"]])
    purchase_keys = pd.MultiIndex.from_frame(purchases[["customer_id", "invoice"]])
    mask = purchase_keys.isin(held_out)
    test = purchases[mask]
    train = purchases[~mask].copy()
    baskets = {
        int(customer_id): set(group["stock_code"].astype(str))  # type: ignore[arg-type]
        for customer_id, group in test.groupby("customer_id")
    }
    cutoffs = {
        int(row.customer_id): pd.Timestamp(row.invoice_date)  # type: ignore[arg-type]
        for row in last_invoice.itertuples(index=False)
    }
    eligible = [
        customer
        for customer in eligible
        if customer in baskets and customer in set(train["customer_id"])
    ]
    return TemporalRecommendationSplit(train, baskets, eligible, cutoffs)


def build_user_item(transactions: pd.DataFrame) -> UserItemData:
    purchases = transactions[(transactions["quantity"] > 0) & ~transactions["is_return"]]
    pivot = purchases.pivot_table(
        index="customer_id",
        columns="stock_code",
        values="quantity",
        aggfunc="sum",
        fill_value=0,
    )
    descriptions = {
        str(code): str(description)
        for code, description in (
            purchases.drop_duplicates("stock_code")
            .set_index("stock_code")["description"]
            .astype(str)
            .to_dict()
            .items()
        )
    }
    popularity = (pivot.values > 0).sum(axis=0).astype(float)
    return UserItemData(
        matrix=pivot.values.astype(float),
        customer_ids=[int(v) for v in pivot.index],
        stock_codes=[str(v) for v in pivot.columns],
        descriptions=descriptions,
        popularity=popularity,
    )


def fit_item_similarity(data: UserItemData) -> np.ndarray:
    binary_items = (data.matrix > 0).astype(float).T
    similarity = cosine_similarity(binary_items)
    np.fill_diagonal(similarity, 0.0)
    return similarity


def _popularity_recommendations(
    data: UserItemData, owned: set[int], n: int
) -> list[Recommendation]:
    maximum = max(float(data.popularity.max()), 1.0)
    ranking = np.argsort(-data.popularity, kind="stable")
    output = []
    for index in ranking:
        if int(index) in owned:
            continue
        code = data.stock_codes[int(index)]
        output.append(
            Recommendation(
                code,
                data.descriptions.get(code, "Unknown product"),
                float(data.popularity[int(index)] / maximum),
                "Popularity fallback for sparse or cold-start history",
                True,
            )
        )
        if len(output) == n:
            break
    return output


def recommend(
    data: UserItemData,
    similarity: np.ndarray,
    customer_id: int,
    n: int = 5,
    mode: str = "replenishment",
) -> list[Recommendation]:
    if customer_id not in data.customer_ids:
        return _popularity_recommendations(data, set(), n)
    user_index = data.customer_ids.index(customer_id)
    owned = set(np.flatnonzero(data.matrix[user_index] > 0).tolist())
    if not owned:
        return _popularity_recommendations(data, owned, n)
    weights = np.log1p(data.matrix[user_index])
    scores = weights @ similarity
    if mode == "discovery":
        scores[list(owned)] = -np.inf
    elif mode != "replenishment":
        raise ValueError("mode must be 'replenishment' or 'discovery'")
    ranked = np.argsort(-scores, kind="stable")
    recommendations = []
    for item_index in ranked:
        item_index = int(item_index)
        if not np.isfinite(scores[item_index]) or scores[item_index] <= 0:
            continue
        source_index = max(owned, key=lambda value: similarity[value, item_index])
        code = data.stock_codes[item_index]
        source = data.descriptions.get(
            data.stock_codes[source_index], data.stock_codes[source_index]
        )
        recommendations.append(
            Recommendation(
                code,
                data.descriptions.get(code, "Unknown product"),
                float(scores[item_index]),
                f"Customers who purchased {source} also purchased this item",
                False,
            )
        )
        if len(recommendations) == n:
            return recommendations
    fallback = _popularity_recommendations(data, set() if mode == "replenishment" else owned, n)
    existing = {item.stock_code for item in recommendations}
    recommendations.extend(item for item in fallback if item.stock_code not in existing)
    return recommendations[:n]


def popularity_recommend(
    data: UserItemData, customer_id: int, n: int = 5, mode: str = "replenishment"
) -> list[str]:
    owned: set[int] = set()
    if mode == "discovery" and customer_id in data.customer_ids:
        user_index = data.customer_ids.index(customer_id)
        owned = set(np.flatnonzero(data.matrix[user_index] > 0).tolist())
    return [item.stock_code for item in _popularity_recommendations(data, owned, n)]


def _ranking_metrics(
    recommendations: list[str], relevant: set[str], k: int
) -> tuple[float, float, float]:
    ranked = recommendations[:k]
    hits = np.array([1.0 if item in relevant else 0.0 for item in ranked])
    recall = float(hits.sum() / len(relevant)) if relevant else 0.0
    discounts = 1 / np.log2(np.arange(2, len(hits) + 2))
    dcg = float((hits * discounts).sum())
    ideal = float(discounts[: min(len(relevant), k)].sum())
    ndcg = dcg / ideal if ideal else 0.0
    precision_at_hits = [hits[: index + 1].mean() for index in range(len(hits)) if hits[index]]
    average_precision = float(sum(precision_at_hits) / min(len(relevant), k)) if relevant else 0.0
    return recall, ndcg, average_precision


def evaluate_recommender(
    split: TemporalRecommendationSplit,
    *,
    k: int = 5,
    mode: str = "replenishment",
    n_boot: int = 1_000,
    seed: int = 42,
) -> tuple[dict, pd.DataFrame, list[dict]]:
    data = build_user_item(split.train)
    similarity = fit_item_similarity(data)
    rows = []
    recommendation_rows: list[dict] = []
    candidate_items: set[str] = set()
    latencies = []
    for customer_id in split.eligible_customers:
        relevant = split.test_baskets[customer_id]
        started = perf_counter()
        candidate_objects = recommend(data, similarity, customer_id, n=k, mode=mode)
        latencies.append((perf_counter() - started) * 1_000)
        candidate = [item.stock_code for item in candidate_objects]
        baseline = popularity_recommend(data, customer_id, n=k, mode=mode)
        candidate_items.update(candidate)
        cand_recall, cand_ndcg, cand_map = _ranking_metrics(candidate, relevant, k)
        base_recall, base_ndcg, base_map = _ranking_metrics(baseline, relevant, k)
        rows.append(
            {
                "customer_id": customer_id,
                "candidate_recall": cand_recall,
                "candidate_ndcg": cand_ndcg,
                "candidate_map": cand_map,
                "baseline_recall": base_recall,
                "baseline_ndcg": base_ndcg,
                "baseline_map": base_map,
            }
        )
        recommendation_rows.extend(
            {"customer_id": customer_id, "rank": rank, **item.to_dict()}
            for rank, item in enumerate(candidate_objects, start=1)
        )
    user_metrics = pd.DataFrame(rows)
    if user_metrics.empty:
        raise ValueError("No customers have enough history for temporal recommendation evaluation")
    effects = {
        name: paired_mean_bootstrap(
            user_metrics[f"candidate_{name}"].to_numpy(),
            user_metrics[f"baseline_{name}"].to_numpy(),
            n_boot=n_boot,
            seed=seed,
        )
        for name in ("recall", "ndcg", "map")
    }
    report = {
        "protocol": "per-customer last-basket temporal holdout",
        "k": k,
        "mode": mode,
        "eligible_customers": len(user_metrics),
        "candidate": {
            name: float(user_metrics[f"candidate_{name}"].mean())
            for name in ("recall", "ndcg", "map")
        },
        "popularity_baseline": {
            name: float(user_metrics[f"baseline_{name}"].mean())
            for name in ("recall", "ndcg", "map")
        },
        "paired_effects": effects,
        "catalogue_coverage": len(candidate_items) / max(len(data.stock_codes), 1),
        "mean_recommended_popularity": float(
            np.mean(
                [
                    data.popularity[data.stock_codes.index(item)] / max(data.popularity.max(), 1)
                    for item in candidate_items
                ]
            )
        )
        if candidate_items
        else 0.0,
        "latency_ms": {
            "median": float(np.median(latencies)),
            "p95": float(np.quantile(latencies, 0.95)),
        },
        "beats_popularity_on_ndcg": bool(float(effects["ndcg"]["lower"]) > 0),
        "cold_start_policy": "popularity fallback",
    }
    return report, user_metrics, recommendation_rows


# Compatibility name: cosine similarity is now explicit and bounded.
def fit_item_neighbors(
    data: UserItemData, metric: str = "cosine", n_neighbors: int = 20
) -> np.ndarray:
    del n_neighbors
    if metric != "cosine":
        raise ValueError(
            "Only cosine is supported because scores are defined as bounded similarities"
        )
    return fit_item_similarity(data)
