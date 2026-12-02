"""Execute the original history statement against SQLite and compare saved rows."""

import argparse
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KEY = [f"card{i}" for i in range(1, 7)] + ["addr1"]
SOURCE = ["TransactionID", "TransactionDT", "TransactionAmt", *KEY]
EXPECTED = ["TransactionID", "proxy_available", "txn_count_1h", "txn_count_24h",
            "txn_amount_24h", "avg_amount_24h", "amount_ratio_24h"]


def query():
    sql = (ROOT / "sql/analysis.sql").read_text(encoding="utf-8-sig")
    start = sql.index("CREATE TABLE behavior_features_c AS")
    return sql[start:sql.index(";", start) + 1]


def boundary_fixture():
    # At t=100000, both lower boundaries enter their windows, two same-second
    # rows and the later row do not. A missing key and a separate key stay distinct.
    rows = [(1, 13599, 2.), (2, 13600, 3.), (3, 96399, 4.),
            (4, 96400, 5.), (5, 99999, 10.), (6, 100000, 20.),
            (7, 100000, 30.), (8, 100001, 40.), (9, 100000, 50.), (10, 100000, 60.)]
    sample = pd.DataFrame(rows, columns=SOURCE[:3]).assign(**dict.fromkeys(KEY, 1.))
    sample.loc[8, "addr1"] = np.nan
    sample.loc[9, "addr1"] = 2
    with sqlite3.connect(":memory:") as db:
        sample.to_sql("transactions", db, index=False)
        db.execute(query())
        results = pd.read_sql_query("SELECT * FROM behavior_features_c", db).set_index("TransactionID")
    for transaction, ratio in [(6, 20/5.5), (7, 30/5.5)]:
        np.testing.assert_allclose(results.loc[transaction], [1, 2, 4, 22, 5.5, ratio])
    np.testing.assert_allclose(results.loc[9], [0, np.nan, np.nan, np.nan, np.nan, np.nan], equal_nan=True)
    np.testing.assert_allclose(results.loc[10], [1, 0, 0, 0, np.nan, np.nan], equal_nan=True)
    print("窗口夹具通过，覆盖端点、同秒、未来、不同主体、无历史及代理缺失")


def full_comparison():
    source = pd.read_csv(ROOT / "data/processed/model_data.csv", usecols=SOURCE + EXPECTED[1:])
    with sqlite3.connect(":memory:") as db:
        source[SOURCE].to_sql("transactions", db, index=False, chunksize=20000)
        db.execute(query())
        generated = pd.read_sql_query("SELECT * FROM behavior_features_c", db).set_index("TransactionID")
    recorded = source[EXPECTED].set_index("TransactionID").loc[generated.index]
    for field in EXPECTED[1:]:
        error = np.nanmax(abs(generated[field] - recorded[field]))
        # MySQL stores intermediate decimals at finite precision in the original export.
        tolerance = 1e-5 if field == "amount_ratio_24h" else 1e-7
        np.testing.assert_allclose(generated[field], recorded[field], atol=tolerance,
                                   rtol=tolerance, equal_nan=True, err_msg=field)
        print(f"{field} 最大绝对差 {error:.6g}")
    print(f"核对 {len(generated):,} 笔历史窗口")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    boundary_fixture()
    if args.full:
        full_comparison()
