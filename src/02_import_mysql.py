"""从 IEEE-CIS 文件导入分析用字段。请在空的项目数据库中运行。"""

from pathlib import Path

import pandas as pd

from mysql_connection import connect

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
TRANSACTION_COLUMNS = {
    "TransactionID": "INT NOT NULL", "TransactionDT": "INT NOT NULL",
    "isFraud": "TINYINT NOT NULL", "TransactionAmt": "DOUBLE NOT NULL",
    "ProductCD": "VARCHAR(8)", "card1": "INT", "card2": "DOUBLE", "card3": "DOUBLE",
    "card4": "VARCHAR(32)", "card5": "DOUBLE", "card6": "VARCHAR(32)",
    "addr1": "DOUBLE", "addr2": "DOUBLE", "dist1": "DOUBLE", "dist2": "DOUBLE",
    "P_emaildomain": "VARCHAR(255)", "R_emaildomain": "VARCHAR(255)",
}
IDENTITY_COLUMNS = {
    "TransactionID": "INT NOT NULL",
    "DeviceType": "VARCHAR(32)", "DeviceInfo": "VARCHAR(512)",
}


def import_table(cursor, table, path, columns):
    names = list(columns)
    definitions = ", ".join(f"`{name}` {sql_type}" for name, sql_type in columns.items())
    cursor.execute(f"CREATE TABLE `{table}` ({definitions}) ENGINE=InnoDB")
    fields = ", ".join(f"`{name}`" for name in names)
    placeholders = ", ".join(["%s"] * len(names))
    statement = f"INSERT INTO `{table}` ({fields}) VALUES ({placeholders})"
    rows = 0
    # 只读取正式 SQL 使用的字段，原 CSV 仍保留完整变量。空值写入 SQL NULL。
    for chunk in pd.read_csv(path, usecols=names, chunksize=20000):
        chunk = chunk[names].astype(object).where(chunk[names].notna(), None)
        cursor.executemany(statement, list(chunk.itertuples(index=False, name=None)))
        rows += len(chunk)
    print(f"{table} 导入 {rows:,} 行")


def main():
    files = [RAW / "train_transaction.csv", RAW / "train_identity.csv"]
    for file in files:
        if not file.is_file():
            raise FileNotFoundError(file)
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SHOW TABLES")
        existing = {name for (name,) in cursor.fetchall()}
        if existing.intersection({"transactions", "identity", "behavior_features_c", "rule_hits_train"}):
            raise RuntimeError("目标库已有项目表。请使用新的项目库执行导入。")
        import_table(cursor, "transactions", files[0], TRANSACTION_COLUMNS)
        import_table(cursor, "identity", files[1], IDENTITY_COLUMNS)
        db.commit()


if __name__ == "__main__":
    main()
