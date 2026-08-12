import pytest


@pytest.fixture(scope="session")
def transactions():
    from cip.data.generate import generate_transactions
    from cip.data.loader import clean_transactions

    return clean_transactions(generate_transactions(n_customers=240, seed=7))


@pytest.fixture()
def con(transactions):
    from cip.data.loader import get_duckdb_connection

    connection = get_duckdb_connection(transactions)
    yield connection
    connection.close()


@pytest.fixture()
def features(con):
    from cip.sql_layer.analytics import customer_features

    return customer_features(con)
