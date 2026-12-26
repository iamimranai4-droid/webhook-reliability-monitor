from psycopg_pool import ConnectionPool


def create_pool(database_url: str) -> ConnectionPool:
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=10,
        timeout=3,
        kwargs={"connect_timeout": 3},
        check=ConnectionPool.check_connection,
        open=False,
    )