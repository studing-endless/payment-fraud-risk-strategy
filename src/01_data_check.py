"""导入前检查原始表规模、标签和关联主键。"""

from pathlib import Path

import pandas as pd


def main():
    raw = Path(__file__).resolve().parents[1] / "data/raw"
    transactions = raw / "train_transaction.csv"
    identities = raw / "train_identity.csv"
    transaction = pd.read_csv(transactions, usecols=["TransactionID", "isFraud"])
    identity = pd.read_csv(identities, usecols=["TransactionID"])
    print("交易表规模：", (len(transaction), len(pd.read_csv(transactions, nrows=0).columns)))
    print("身份表规模：", (len(identity), len(pd.read_csv(identities, nrows=0).columns)))
    print("全量探索标签分布：", transaction.isFraud.value_counts(dropna=False).to_dict())
    print("全量探索欺诈率：", transaction.isFraud.mean())
    for name, frame in [("交易表", transaction), ("身份表", identity)]:
        assert frame.TransactionID.notna().all() and frame.TransactionID.is_unique, f"{name}主键异常"
    assert identity.TransactionID.isin(transaction.TransactionID).all(), "身份表出现无法关联的交易"
    print(f"身份覆盖率：{len(identity) / len(transaction):.4%}")


if __name__ == "__main__":
    main()
