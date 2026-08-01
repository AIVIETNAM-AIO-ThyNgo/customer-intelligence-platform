from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors


@dataclass
class UserItemData:
    matrix: np.ndarray          # users x items
    customer_ids: list
    stock_codes: list


def build_user_item(transactions: pd.DataFrame) -> UserItemData:
    pivot = transactions.pivot_table(
        index="customer_id", columns="stock_code",
        values="quantity", aggfunc="sum", fill_value=0)
    return UserItemData(matrix=pivot.values.astype(float),
                        customer_ids=list(pivot.index),
                        stock_codes=list(pivot.columns))


def fit_item_neighbors(data: UserItemData, metric: str = "cosine",
                       n_neighbors: int = 20) -> NearestNeighbors:
    item_matrix = data.matrix.T  # items x users
    n = min(n_neighbors, item_matrix.shape[0])
    model = NearestNeighbors(metric=metric, n_neighbors=n)
    model.fit(item_matrix)
    return model


def recommend(data: UserItemData, model: NearestNeighbors,
              customer_id: int, n: int = 5) -> list:
    if customer_id not in data.customer_ids:
        return []
    u = data.customer_ids.index(customer_id)
    owned_idx = set(np.where(data.matrix[u] > 0)[0].tolist())
    if not owned_idx:
        return []
    item_matrix = data.matrix.T
    scores: dict[int, float] = {}
    for i in owned_idx:
        dist, idx = model.kneighbors(item_matrix[i].reshape(1, -1))
        for d, j in zip(dist[0], idx[0]):
            j = int(j)
            if j in owned_idx:
                continue
            scores[j] = scores.get(j, 0.0) + (1.0 - float(d))  # cosine sim
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:n]
    return [data.stock_codes[j] for j, _ in ranked]
