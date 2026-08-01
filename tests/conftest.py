import pytest


@pytest.fixture
def transactions():
    from cip.data.generate import generate_transactions
    from cip.data.loader import clean_transactions
    return clean_transactions(generate_transactions(n_customers=300, seed=1))


@pytest.fixture
def con(transactions):
    from cip.data.loader import get_duckdb_connection
    return get_duckdb_connection(transactions)


@pytest.fixture
def features(con):
    from cip.sql_layer.analytics import customer_features
    return customer_features(con)
