from cip.action.recommender import build_user_item, fit_item_neighbors, recommend


def test_user_item_shape(transactions):
    data = build_user_item(transactions)
    assert data.matrix.shape[0] == len(data.customer_ids)
    assert data.matrix.shape[1] == len(data.stock_codes)


def test_recommend_excludes_owned(transactions):
    data = build_user_item(transactions)
    model = fit_item_neighbors(data, metric="cosine", n_neighbors=10)
    cid = data.customer_ids[0]
    recs = recommend(data, model, cid, n=5)
    assert len(recs) <= 5
    u = data.customer_ids.index(cid)
    owned = {data.stock_codes[i] for i in range(len(data.stock_codes))
             if data.matrix[u, i] > 0}
    assert all(r not in owned for r in recs)
    assert all(r in data.stock_codes for r in recs)
