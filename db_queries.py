from __future__ import annotations

from typing import Iterable, Optional

import pandas as pd
from sqlalchemy.engine import Engine, Connection


DEFAULT_LIMIT = 2_000_000  # safety guard


def _as_tuple(values: Optional[Iterable[int | str]]) -> Optional[tuple]:
    if values is None:
        return None
    v = tuple(values)
    return v if len(v) > 0 else None


def load_sales(
    conn: Engine | Connection,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    stores: Optional[Iterable[int]] = None,
    skus: Optional[Iterable[int]] = None,
    *,
    limit: int = DEFAULT_LIMIT,
) -> pd.DataFrame:
    """
    Load sales into a DataFrame.
    MySQL-compatible SQL, parameterized. Dates should be in 'YYYY-MM-DD' format.
    """
    store_list = _as_tuple(stores)
    sku_list = _as_tuple(skus)

    sql = [
        "SELECT sales_date, store_id, sku_id, qty, price, promo_flag",
        "FROM fact_sales",
        "WHERE 1=1",
    ]
    params: dict[str, object] = {}
    if start_date:
        sql.append("AND sales_date >= %(start_date)s")
        params["start_date"] = start_date
    if end_date:
        sql.append("AND sales_date <= %(end_date)s")
        params["end_date"] = end_date
    if store_list is not None:
        sql.append("AND store_id IN %(stores)s")
        params["stores"] = store_list
    if sku_list is not None:
        sql.append("AND sku_id IN %(skus)s")
        params["skus"] = sku_list
    sql.append("ORDER BY sales_date, store_id, sku_id")
    sql.append("LIMIT %(limit)s")
    params["limit"] = int(limit)

    query = "\n".join(sql)
    df = pd.read_sql_query(query, conn, params=params)
    return df


def load_inventory(
    conn: Engine | Connection,
    as_of_latest: bool = True,
    *,
    limit: int = DEFAULT_LIMIT,
) -> pd.DataFrame:
    """Load inventory snapshots. If as_of_latest=True, pick latest per (store, sku)."""
    if as_of_latest:
        query = (
            "SELECT t.as_of_ts, t.store_id, t.sku_id, t.on_hand, t.in_transit\n"
            "FROM inv_snapshot t\n"
            "JOIN (\n"
            "  SELECT store_id, sku_id, MAX(as_of_ts) AS max_ts\n"
            "  FROM inv_snapshot\n"
            "  GROUP BY store_id, sku_id\n"
            ") m ON m.store_id = t.store_id AND m.sku_id = t.sku_id AND m.max_ts = t.as_of_ts\n"
            "LIMIT %(limit)s"
        )
        return pd.read_sql_query(query, conn, params={"limit": int(limit)})
    else:
        query = (
            "SELECT as_of_ts, store_id, sku_id, on_hand, in_transit\n"
            "FROM inv_snapshot\n"
            "ORDER BY as_of_ts DESC\n"
            "LIMIT %(limit)s"
        )
        return pd.read_sql_query(query, conn, params={"limit": int(limit)})


def load_lead_times(
    conn: Engine | Connection,
    *,
    limit: int = DEFAULT_LIMIT,
) -> pd.DataFrame:
    query = (
        "SELECT supplier_id, sku_id, lead_time_days, lead_time_std\n"
        "FROM lead_times\n"
        "LIMIT %(limit)s"
    )
    return pd.read_sql_query(query, conn, params={"limit": int(limit)})


def load_sku_master(
    conn: Engine | Connection,
    *,
    limit: int = DEFAULT_LIMIT,
) -> pd.DataFrame:
    query = (
        "SELECT sku_id, category, brand, case_pack, shelf_life_days, moq, perishable_flag\n"
        "FROM dim_sku\n"
        "LIMIT %(limit)s"
    )
    return pd.read_sql_query(query, conn, params={"limit": int(limit)})


