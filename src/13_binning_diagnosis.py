import pandas as pd
import numpy as np

cols = ["card1", "addr1", "DeviceInfo"]

df = pd.read_csv(
    "data/processed/model_data.csv",
    usecols=["TransactionDT", "isFraud"] + cols
)

train = df[df["TransactionDT"] < 10438003]

valid = df[
    (df["TransactionDT"] >= 10438003) &
    (df["TransactionDT"] < 13151880)
]

results = []

for col in cols:

    x = train[col].astype("string")
    v = valid[col].astype("string")

    counts = x.value_counts()

    print(f"\n特征：{col}")
    print("训练集类别数：", x.nunique())
    print("验证集类别数：", v.nunique())

    # 验证集出现的全新类别
    unseen = v.notna() & ~v.isin(counts.index)

    for ratio in [0.005, 0.01, 0.02]:

        keep = counts[
            counts >= len(train) * ratio
        ].index

        train_other = x.notna() & ~x.isin(keep)
        valid_other = v.notna() & ~v.isin(keep)

        results.append({
            "feature": col,
            "threshold": ratio,
            "min_count": int(
                np.ceil(len(train) * ratio)
            ),
            "original_categories": len(counts),
            "retained_categories": len(keep),
            "train_other_pct": train_other.mean()*100,
            "valid_other_pct": valid_other.mean()*100,
            "valid_unseen_pct": unseen.mean()*100
        })

result = pd.DataFrame(results)

print("\n===== 分箱稳健性诊断 =====")
print(result.round(4).to_string(index=False))

result.to_csv(
    "outputs/binning_diagnosis.csv",
    index=False
)
