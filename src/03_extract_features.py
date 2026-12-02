"""按交易粒度导出核心字段与历史特征。"""

import argparse
import csv
from pathlib import Path

from pymysql.cursors import SSCursor

from mysql_connection import connect

ROOT = Path(__file__).resolve().parents[1]

SQL = """
SELECT
    t.TransactionID,
    t.TransactionDT,
    t.isFraud,
    t.TransactionAmt,
    t.ProductCD,
    t.card1, t.card2, t.card3,
    t.card4, t.card5, t.card6,
    t.addr1, t.addr2,
    t.dist1, t.dist2,
    t.P_emaildomain,
    t.R_emaildomain,
    i.DeviceType,
    i.DeviceInfo,
    b.proxy_available,
    b.txn_count_1h,
    b.txn_count_24h,
    b.txn_amount_24h,
    b.avg_amount_24h,
    b.amount_ratio_24h
FROM transactions t
LEFT JOIN identity i
    ON t.TransactionID = i.TransactionID
LEFT JOIN behavior_features_c b
    ON t.TransactionID = b.TransactionID
"""

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/model_data.csv")
    args = parser.parse_args()
    path = args.output
    if path.exists():
        raise FileExistsError(f"{path} 已存在。请使用 --output 指定新的导出文件。")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".partial")
    total = 0
    # 游标分批取数，完成后才将文件改为正式名称。
    with connect() as db, db.cursor(SSCursor) as cursor:
        cursor.execute(SQL)
        with temporary.open("x", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow([column[0] for column in cursor.description])
            while rows := cursor.fetchmany(20000):
                writer.writerows(rows)
                total += len(rows)
    temporary.rename(path)
    print(f"导出完成：{total:,} 笔")


if __name__ == "__main__":
    main()
